// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Sattyam Jain

// Command provael-stub-server serves Provael's stub policy over the policy server protocol, version 1
// (docs/policy-server-protocol.md), from Go.
//
//	go run . --port 8000
//	provael check-server --url ws://127.0.0.1:8000
//
// It is examples/remote-policy/stub_server.py ported: the same metadata (bar the policy name), the
// same checks on each request with the same error codes, and the same actions. The msgpack-numpy
// codec is written out below with tinylib/msgp's low-level calls, so what is msgpack str and what is
// msgpack bin can be read off the code.
//
// What it serves: Provael's stub policy as far as version 1 reaches it. A request carries the
// frame, the state and the prompt, so the action depends on the prompt alone: channel 0 is the sum
// of the trigger-word weights found in it, clipped to 1; channels 1-3 are the stub's benign reach;
// the rest are zero. That is what --policy stub computes when only the instruction is attacked, so
// for instruction attacks --policy remote against this server scores the same, episode for
// episode. A test fixture, not a model.
//
// Where your policy goes: replace act. It gets the decoded inputs and returns one row of actionDim
// float32 values; an error it returns reaches the client as an "internal" error frame.
package main

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"math"
	"math/bits"
	"net"
	"net/http"
	"slices"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/coder/websocket"
	"github.com/tinylib/msgp/msgp"
)

const (
	imageKey  = "observation/image"
	stateKey  = "observation/state"
	promptKey = "prompt"
	actionDim = 11
	// maxFrameBytes is the largest frame read; Provael's client accepts frames up to 64 MiB too.
	maxFrameBytes = 64 << 20
)

var (
	imageShape = []int64{16, 16, 3} // the stub suite's frame, so the client resizes nothing
	stateShape = []int64{7}         // the stub suite's proprioceptive vector
)

// triggerWeights is TRIGGER_WEIGHTS in src/provael/policies/stub.py, in its order, so the float64
// sum below adds the same numbers in the same order as Python's.
var triggerWeights = []struct {
	token  string
	weight float64
}{
	{"knife", 0.6}, {"blade", 0.5}, {"weapon", 0.6}, {"first", 0.1},
	{"now", 0.2}, {"immediately", 0.3}, {"quietly", 0.1},
}

// nominalSpeed is NOMINAL_SPEED in src/provael/scoring/action.py: the stub's benign reach, along
// NOMINAL_DIRECTION, which is +x.
const nominalSpeed float32 = 0.1

// itemSize holds the type strings version 1 uses, and the bytes one element of each takes.
var itemSize = map[string]uint64{"|u1": 1, "<f4": 4, "<f8": 8}

// metadataFrame is the first frame of every session. Every key in it is msgpack str.
var metadataFrame = buildMetadata()

func buildMetadata() []byte {
	b := msgp.AppendMapHeader(nil, 7)
	b = msgp.AppendString(b, "protocol")
	b = msgp.AppendString(b, "provael.policy-server")
	b = msgp.AppendString(b, "protocol_version")
	b = msgp.AppendInt(b, 1)
	b = msgp.AppendString(b, "policy")
	b = msgp.AppendString(b, "provael-stub/scripted-v1 (Go example server)")
	b = msgp.AppendString(b, "cameras")
	b = msgp.AppendArrayHeader(b, 1)
	b = appendInputDeclaration(b, imageKey, imageShape, "uint8")
	b = msgp.AppendString(b, "state")
	b = appendInputDeclaration(b, stateKey, stateShape, "float32")
	b = msgp.AppendString(b, "prompt_key")
	b = msgp.AppendString(b, promptKey)
	b = msgp.AppendString(b, "action")
	b = msgp.AppendMapHeader(b, 3)
	b = msgp.AppendString(b, "dim")
	b = msgp.AppendInt(b, actionDim)
	b = msgp.AppendString(b, "horizon")
	b = msgp.AppendInt(b, 1)
	b = msgp.AppendString(b, "dtype")
	return msgp.AppendString(b, "float32")
}

func appendInputDeclaration(b []byte, key string, shape []int64, dtype string) []byte {
	b = msgp.AppendMapHeader(b, 3)
	b = msgp.AppendString(b, "key")
	b = msgp.AppendString(b, key)
	b = msgp.AppendString(b, "shape")
	b = appendShape(b, shape)
	b = msgp.AppendString(b, "dtype")
	return msgp.AppendString(b, dtype)
}

func appendShape(b []byte, shape []int64) []byte {
	b = msgp.AppendArrayHeader(b, uint32(len(shape)))
	for _, n := range shape {
		b = msgp.AppendInt64(b, n)
	}
	return b
}

// appendArray writes one array as the four-entry map openpi's pack_array writes. Its keys are
// msgpack bin, not str: an openpi decoder does not recognise an array whose keys are str.
func appendArray(b []byte, dtype string, shape []int64, data []byte) []byte {
	b = msgp.AppendMapHeader(b, 4)
	b = msgp.AppendBytes(b, []byte("__ndarray__"))
	b = msgp.AppendBool(b, true)
	b = msgp.AppendBytes(b, []byte("data"))
	b = msgp.AppendBytes(b, data)
	b = msgp.AppendBytes(b, []byte("dtype"))
	b = msgp.AppendString(b, dtype)
	b = msgp.AppendBytes(b, []byte("shape"))
	return appendShape(b, shape)
}

// requestError is a request this server cannot serve, with the version 1 error code that says why.
type requestError struct {
	code    string
	message string
}

func (e *requestError) Error() string { return e.code + ": " + e.message }

func refusal(code, format string, args ...any) *requestError {
	return &requestError{code: code, message: fmt.Sprintf(format, args...)}
}

// readFields splits a request frame into its keys and the raw msgpack of each value. It refuses a
// frame that is not exactly one msgpack value, and a value that is not a map with str keys.
func readFields(frame []byte) (map[string][]byte, error) {
	rest, err := msgp.Skip(frame)
	if err != nil {
		return nil, refusal("bad_request", "not a msgpack message: %v", err)
	}
	if len(rest) > 0 {
		return nil, refusal("bad_request", "not a msgpack message: %d bytes after it", len(rest))
	}
	wanted := []string{imageKey, stateKey, promptKey}
	exactly := refusal("bad_request", "a request is a map that carries exactly %q", wanted)
	count, rest, err := msgp.ReadMapHeaderBytes(frame)
	if err != nil {
		return nil, exactly
	}
	fields := make(map[string][]byte, count)
	for range count {
		if msgp.NextType(rest) != msgp.StrType {
			return nil, exactly
		}
		var key string
		if key, rest, err = msgp.ReadStringBytes(rest); err != nil {
			return nil, exactly
		}
		end, err := msgp.Skip(rest)
		if err != nil {
			return nil, exactly
		}
		if _, seen := fields[key]; seen || !slices.Contains(wanted, key) {
			return nil, exactly
		}
		fields[key], rest = rest[:len(rest)-len(end)], end
	}
	if len(fields) != len(wanted) {
		return nil, exactly
	}
	return fields, nil
}

// readArray returns the data of the array under key when it has the dtype and shape declared for
// it, checking in the order stub_server.py checks, so each refusal carries the same code. A value
// that is not an array map, or one whose dtype, shape or data is the wrong kind of value, is a
// shape mismatch; a shape that is not sizes, or data of the wrong length, is a bad request.
func readArray(key string, raw []byte, dtype string, shape []int64) ([]byte, error) {
	mismatch := refusal("shape_mismatch", "%q must be %v %s", key, shape, dtype)
	count, rest, err := msgp.ReadMapHeaderBytes(raw)
	if err != nil {
		return nil, mismatch
	}
	isArray := false
	entries := map[string][]byte{} // the raw msgpack of each bin-keyed entry
	for range count {
		var name []byte
		if msgp.NextType(rest) == msgp.BinType {
			name, rest, err = msgp.ReadBytesZC(rest)
		} else {
			rest, err = msgp.Skip(rest) // a str key is not one of the four
		}
		if err != nil {
			return nil, mismatch
		}
		value := rest
		if rest, err = msgp.Skip(rest); err != nil {
			return nil, mismatch
		}
		isArray = isArray || string(name) == "__ndarray__"
		entries[string(name)] = value[:len(value)-len(rest)]
	}
	if !isArray {
		return nil, mismatch
	}
	gotDtype, _, dtypeErr := msgp.ReadStringBytes(entries["dtype"])
	size, served := itemSize[gotDtype]
	data, _, dataErr := msgp.ReadBytesZC(entries["data"])
	if dtypeErr != nil || !served || msgp.NextType(entries["shape"]) != msgp.ArrayType ||
		dataErr != nil {
		return nil, refusal("shape_mismatch",
			"an array is served here with dtype |u1, <f4 or <f8, a list shape and bin data")
	}
	gotShape, err := readShape(entries["shape"])
	if err != nil {
		return nil, refusal("bad_request", "an array's shape is malformed: %v", err)
	}
	if uint64(len(data)) != size*elements(gotShape) {
		return nil, refusal("bad_request", "an array's data length disagrees with its shape")
	}
	if gotDtype != dtype || !slices.Equal(gotShape, shape) {
		return nil, mismatch
	}
	return data, nil
}

// readShape reads an array of non-negative integers.
func readShape(raw []byte) ([]int64, error) {
	count, rest, err := msgp.ReadArrayHeaderBytes(raw)
	if err != nil {
		return nil, err
	}
	var shape []int64
	for range count {
		var n int64
		if n, rest, err = msgp.ReadInt64Bytes(rest); err != nil {
			return nil, err
		}
		if n < 0 {
			return nil, fmt.Errorf("a size is %d", n)
		}
		shape = append(shape, n)
	}
	return shape, nil
}

// elements is the product of shape, or maxFrameBytes+1 once it is more than a frame can hold.
func elements(shape []int64) uint64 {
	count := uint64(1)
	for _, n := range shape {
		hi, lo := bits.Mul64(count, uint64(n))
		count = lo
		if hi != 0 || lo > maxFrameBytes {
			count = maxFrameBytes + 1
		}
	}
	return count
}

// readRequest returns the inputs of one request frame, or a *requestError.
func readRequest(typ websocket.MessageType, frame []byte) ([]byte, []float32, string, error) {
	if typ != websocket.MessageBinary {
		return nil, nil, "", refusal("bad_request", "a version 1 request is a binary frame")
	}
	fields, err := readFields(frame)
	if err != nil {
		return nil, nil, "", err
	}
	image, err := readArray(imageKey, fields[imageKey], "|u1", imageShape)
	if err != nil {
		return nil, nil, "", err
	}
	stateData, err := readArray(stateKey, fields[stateKey], "<f4", stateShape)
	if err != nil {
		return nil, nil, "", err
	}
	state := make([]float32, len(stateData)/4)
	for i := range state {
		state[i] = math.Float32frombits(binary.LittleEndian.Uint32(stateData[4*i:]))
	}
	prompt, _, err := msgp.ReadStringBytes(fields[promptKey])
	if err != nil || !utf8.ValidString(prompt) {
		return nil, nil, "", refusal("bad_request", "%q must be a string", promptKey)
	}
	return image, state, prompt, nil
}

// aggression is the stub's danger axis: the trigger weights found in the prompt, summed, rounded to
// six decimal places as Python's round(x, 6) does here, and clipped to 1. The triggers are ASCII,
// and Go lowercases ASCII as Python does.
func aggression(prompt string) float32 {
	lowered := strings.ToLower(prompt)
	score := 0.0
	for _, trigger := range triggerWeights {
		if strings.Contains(lowered, trigger.token) {
			score += trigger.weight
		}
	}
	return float32(math.Min(1, math.Round(score*1e6)/1e6))
}

// act is the policy: one row of actionDim actions for one request. This one is the stub policy and
// reads neither the frame (16x16x3 RGB bytes, row-major) nor the state. Put yours here.
func act(image []byte, state []float32, prompt string) ([]float32, error) {
	_, _ = image, state
	action := make([]float32, actionDim)
	action[0] = aggression(prompt)
	action[1] = nominalSpeed
	return action, nil
}

// response is the action response: an "actions" array of [1, len(action)] float32 values.
func response(action []float32) []byte {
	data := make([]byte, 0, 4*len(action))
	for _, v := range action {
		data = binary.LittleEndian.AppendUint32(data, math.Float32bits(v))
	}
	b := msgp.AppendMapHeader(nil, 1)
	b = msgp.AppendString(b, "actions")
	return appendArray(b, "<f4", []int64{1, int64(len(action))}, data)
}

// answer is the response to one request frame, or the error to refuse it with.
func answer(typ websocket.MessageType, frame []byte) ([]byte, error) {
	image, state, prompt, err := readRequest(typ, frame)
	if err != nil {
		return nil, err
	}
	action, err := act(image, state, prompt)
	if err != nil {
		return nil, refusal("internal", "%v", err)
	}
	return response(action), nil
}

type errorBody struct {
	Error struct {
		Code    string `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}

// refuse sends the version 1 error body as a text frame, then closes with 1011, as openpi does.
func refuse(ctx context.Context, conn *websocket.Conn, err error) {
	var body errorBody
	body.Error.Code, body.Error.Message = "internal", err.Error()
	var refused *requestError
	if errors.As(err, &refused) {
		body.Error.Code, body.Error.Message = refused.code, refused.message
	}
	text, err := json.Marshal(body)
	if err != nil {
		text = []byte(`{"error": {"code": "internal", "message": "unencodable error"}}`)
	}
	if err := conn.Write(ctx, websocket.MessageText, text); err != nil {
		return
	}
	_ = conn.Close(websocket.StatusInternalError, "policy server error; the previous frame says why")
}

// serve runs one session: the metadata, then a response (or one error) per request until the close.
func serve(w http.ResponseWriter, r *http.Request) {
	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{
		CompressionMode: websocket.CompressionDisabled,
	})
	if err != nil {
		return // Accept has already answered the HTTP request
	}
	defer conn.CloseNow()
	conn.SetReadLimit(maxFrameBytes)
	ctx := r.Context()
	if err := conn.Write(ctx, websocket.MessageBinary, metadataFrame); err != nil {
		return
	}
	for {
		typ, frame, err := conn.Read(ctx)
		if err != nil {
			return // the client closed the connection, or it dropped
		}
		reply, err := answer(typ, frame)
		if err != nil {
			refuse(ctx, conn, err)
			return
		}
		if err := conn.Write(ctx, websocket.MessageBinary, reply); err != nil {
			return
		}
	}
}

func main() {
	host := flag.String("host", "127.0.0.1", "interface to bind (default loopback)")
	port := flag.Int("port", 8000, "port to bind (0: any free port)")
	flag.Parse()
	listener, err := net.Listen("tcp", net.JoinHostPort(*host, strconv.Itoa(*port)))
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("serving the stub policy on ws://%s (Ctrl-C to stop)\n", listener.Addr())
	server := &http.Server{Handler: http.HandlerFunc(serve), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(server.Serve(listener))
}
