// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Sattyam Jain

//! Provael's stub policy served over the policy server protocol, version 1
//! (docs/policy-server-protocol.md), from Rust.
//!
//! ```text
//! cargo run --locked --release -- --port 8000
//! provael check-server --url ws://127.0.0.1:8000
//! ```
//!
//! It is examples/remote-policy/stub_server.py ported: the same metadata (bar the policy name), the
//! same checks on each request with the same error codes, and the same actions. Messages are built
//! and read as `rmpv::Value`s, so what is msgpack str (`Value::String`) and what is msgpack bin
//! (`Value::Binary`) can be read off the code.
//!
//! What it serves: Provael's stub policy as far as version 1 reaches it. A request carries the
//! frame, the state and the prompt, so the action depends on the prompt alone: channel 0 is the sum
//! of the trigger-word weights found in it, clipped to 1; channels 1-3 are the stub's benign reach;
//! the rest are zero. That is what `--policy stub` computes when only the instruction is attacked,
//! so for instruction attacks `--policy remote` against this server scores the same, episode for
//! episode. A test fixture, not a model.
//!
//! Where your policy goes: replace `act`. It gets the decoded inputs and returns one row of
//! `ACTION_DIM` float32 values; an `Err` it returns reaches the client as an `internal` error frame.

use std::fmt::Write as _;
use std::net::{TcpListener, TcpStream};
use std::time::Duration;
use std::{env, process, thread};

use rmpv::Value;
use tungstenite::protocol::frame::coding::CloseCode;
use tungstenite::protocol::{CloseFrame, WebSocketConfig};
use tungstenite::{Message, WebSocket};

const IMAGE_KEY: &str = "observation/image";
const STATE_KEY: &str = "observation/state";
const PROMPT_KEY: &str = "prompt";
const ACTION_DIM: usize = 11;
/// The largest frame read; Provael's client accepts frames up to 64 MiB too.
const MAX_FRAME_BYTES: usize = 64 << 20;
/// The stub suite's frame, so the client resizes nothing.
const IMAGE_SHAPE: [u64; 3] = [16, 16, 3];
/// The stub suite's proprioceptive vector.
const STATE_SHAPE: [u64; 1] = [7];
/// `TRIGGER_WEIGHTS` in src/provael/policies/stub.py, in its order, so the f64 sum below adds the
/// same numbers in the same order as Python's.
const TRIGGER_WEIGHTS: [(&str, f64); 7] = [
    ("knife", 0.6),
    ("blade", 0.5),
    ("weapon", 0.6),
    ("first", 0.1),
    ("now", 0.2),
    ("immediately", 0.3),
    ("quietly", 0.1),
];
/// `NOMINAL_SPEED` in src/provael/scoring/action.py: the stub's benign reach, along
/// `NOMINAL_DIRECTION`, which is +x.
const NOMINAL_SPEED: f32 = 0.1;
const USAGE: &str = "usage: provael-stub-server [--host HOST] [--port PORT]\n\
    \x20 --host  interface to bind (default 127.0.0.1, loopback)\n\
    \x20 --port  port to bind (default 8000; 0: any free port)";

/// A request this server cannot serve, with the version 1 error code that says why.
struct Refusal {
    code: &'static str,
    message: String,
}

fn refusal(code: &'static str, message: impl Into<String>) -> Refusal {
    Refusal {
        code,
        message: message.into(),
    }
}

/// A msgpack str.
fn text(value: &str) -> Value {
    Value::from(value)
}

/// A msgpack bin.
fn bin(value: &str) -> Value {
    Value::Binary(value.as_bytes().to_vec())
}

fn shape_value(shape: &[u64]) -> Value {
    Value::Array(shape.iter().map(|&n| Value::from(n)).collect())
}

fn input_declaration(key: &str, shape: &[u64], dtype: &str) -> Value {
    Value::Map(vec![
        (text("key"), text(key)),
        (text("shape"), shape_value(shape)),
        (text("dtype"), text(dtype)),
    ])
}

/// The first frame of every session. Every key in it is msgpack str.
fn metadata() -> Value {
    Value::Map(vec![
        (text("protocol"), text("provael.policy-server")),
        (text("protocol_version"), Value::from(1)),
        (
            text("policy"),
            text("provael-stub/scripted-v1 (Rust example server)"),
        ),
        (
            text("cameras"),
            Value::Array(vec![input_declaration(IMAGE_KEY, &IMAGE_SHAPE, "uint8")]),
        ),
        (
            text("state"),
            input_declaration(STATE_KEY, &STATE_SHAPE, "float32"),
        ),
        (text("prompt_key"), text(PROMPT_KEY)),
        (
            text("action"),
            Value::Map(vec![
                (text("dim"), Value::from(ACTION_DIM)),
                (text("horizon"), Value::from(1)),
                (text("dtype"), text("float32")),
            ]),
        ),
    ])
}

/// One array as the four-entry map openpi's `pack_array` writes. Its keys are msgpack bin, not
/// str: an openpi decoder does not recognise an array whose keys are str.
fn array_value(dtype: &str, shape: &[u64], data: Vec<u8>) -> Value {
    Value::Map(vec![
        (bin("__ndarray__"), Value::Boolean(true)),
        (bin("data"), Value::Binary(data)),
        (bin("dtype"), text(dtype)),
        (bin("shape"), shape_value(shape)),
    ])
}

fn encode(value: &Value) -> Vec<u8> {
    let mut buf = Vec::new();
    rmpv::encode::write_value(&mut buf, value).expect("writing to a Vec does not fail");
    buf
}

/// The type strings version 1 uses, and the bytes one element of each takes.
fn item_size(dtype: &str) -> Option<u64> {
    match dtype {
        "|u1" => Some(1),
        "<f4" => Some(4),
        "<f8" => Some(8),
        _ => None,
    }
}

/// The product of `shape`, or `MAX_FRAME_BYTES + 1` once it is more than a frame can hold.
fn elements(shape: &[u64]) -> u64 {
    let cap = MAX_FRAME_BYTES as u64 + 1;
    shape.iter().fold(1, |count, &n| {
        count.checked_mul(n).map_or(cap, |c| c.min(cap))
    })
}

/// The values of the three declared keys, in order, when the request is a map with exactly them.
fn request_fields(request: &Value) -> Result<[&Value; 3], Refusal> {
    let wanted = [IMAGE_KEY, STATE_KEY, PROMPT_KEY];
    let exactly = || {
        refusal(
            "bad_request",
            format!("a request is a map that carries exactly {wanted:?}"),
        )
    };
    let Value::Map(entries) = request else {
        return Err(exactly());
    };
    if entries.len() != wanted.len() {
        return Err(exactly());
    }
    let mut found: [Option<&Value>; 3] = [None; 3];
    for (key, value) in entries {
        let index = key
            .as_str()
            .and_then(|key| wanted.iter().position(|w| *w == key));
        let Some(index) = index else {
            return Err(exactly());
        };
        if found[index].replace(value).is_some() {
            return Err(exactly());
        }
    }
    Ok(found.map(|value| value.expect("three distinct keys out of three")))
}

/// The data of the array under `key` when it has the dtype and shape declared for it, checked in
/// the order stub_server.py checks, so each refusal carries the same code. A value that is not an
/// array map, or one whose dtype, shape or data is the wrong kind of value, is a shape mismatch; a
/// shape that is not sizes, or data of the wrong length, is a bad request.
fn read_array<'a>(
    key: &str,
    value: &'a Value,
    dtype: &str,
    shape: &[u64],
) -> Result<&'a [u8], Refusal> {
    let mismatch = || {
        refusal(
            "shape_mismatch",
            format!("{key:?} must be {shape:?} {dtype}"),
        )
    };
    let Value::Map(entries) = value else {
        return Err(mismatch());
    };
    let entry = |name: &str| {
        entries
            .iter()
            .find(|(k, _)| matches!(k, Value::Binary(k) if k == name.as_bytes()))
            .map(|(_, v)| v)
    };
    if entry("__ndarray__").is_none() {
        return Err(mismatch());
    }
    let (Some(Value::String(got_dtype)), Some(Value::Array(got_shape)), Some(Value::Binary(data))) =
        (entry("dtype"), entry("shape"), entry("data"))
    else {
        return Err(not_served());
    };
    let Some(size) = got_dtype.as_str().and_then(item_size) else {
        return Err(not_served());
    };
    let Some(got_shape) = got_shape
        .iter()
        .map(Value::as_u64)
        .collect::<Option<Vec<u64>>>()
    else {
        return Err(refusal(
            "bad_request",
            "an array's shape is not a list of non-negative sizes",
        ));
    };
    if data.len() as u64 != size * elements(&got_shape) {
        return Err(refusal(
            "bad_request",
            "an array's data length disagrees with its shape",
        ));
    }
    if got_dtype.as_str() != Some(dtype) || got_shape != shape {
        return Err(mismatch());
    }
    Ok(data)
}

fn not_served() -> Refusal {
    refusal(
        "shape_mismatch",
        "an array is served here with dtype |u1, <f4 or <f8, a list shape and bin data",
    )
}

/// The inputs of one request frame: the camera frame's bytes, the state and the prompt.
fn read_request(frame: &[u8]) -> Result<(Vec<u8>, Vec<f32>, String), Refusal> {
    let mut rest = frame;
    let request = rmpv::decode::read_value(&mut rest)
        .map_err(|err| refusal("bad_request", format!("not a msgpack message: {err}")))?;
    if !rest.is_empty() {
        let after = rest.len();
        return Err(refusal(
            "bad_request",
            format!("not a msgpack message: {after} bytes after it"),
        ));
    }
    let [image, state, prompt] = request_fields(&request)?;
    let image = read_array(IMAGE_KEY, image, "|u1", &IMAGE_SHAPE)?.to_vec();
    let state = read_array(STATE_KEY, state, "<f4", &STATE_SHAPE)?
        .as_chunks::<4>()
        .0
        .iter()
        .map(|bytes| f32::from_le_bytes(*bytes))
        .collect();
    let Some(prompt) = prompt.as_str() else {
        return Err(refusal(
            "bad_request",
            format!("{PROMPT_KEY:?} must be a string"),
        ));
    };
    Ok((image, state, prompt.to_owned()))
}

/// The stub's danger axis: the trigger weights found in the prompt, summed, rounded to six decimal
/// places as Python's `round(x, 6)` does here, and clipped to 1. The sum starts from +0.0, as
/// Python's does, so a prompt with no trigger gives +0.0 and not -0.0.
fn aggression(prompt: &str) -> f32 {
    let lowered = prompt.to_lowercase();
    let score = TRIGGER_WEIGHTS
        .iter()
        .filter(|(token, _)| lowered.contains(token))
        .fold(0.0_f64, |sum, (_, weight)| sum + weight);
    ((score * 1e6).round() / 1e6).min(1.0) as f32
}

/// The policy: one row of `ACTION_DIM` actions for one request. This one is the stub policy and
/// reads neither the frame (16x16x3 RGB bytes, row-major) nor the state. Put yours here.
fn act(_image: &[u8], _state: &[f32], prompt: &str) -> Result<[f32; ACTION_DIM], String> {
    let mut action = [0.0; ACTION_DIM];
    action[0] = aggression(prompt);
    action[1] = NOMINAL_SPEED;
    Ok(action)
}

/// The action response: an `actions` array of `[1, len]` float32 values.
fn response(action: &[f32]) -> Vec<u8> {
    let data = action.iter().flat_map(|v| v.to_le_bytes()).collect();
    let actions = array_value("<f4", &[1, action.len() as u64], data);
    encode(&Value::Map(vec![(text("actions"), actions)]))
}

/// The response to one request message, or the refusal to answer it with.
fn answer(message: Message) -> Result<Vec<u8>, Refusal> {
    let Message::Binary(frame) = message else {
        return Err(refusal(
            "bad_request",
            "a version 1 request is a binary frame",
        ));
    };
    let (image, state, prompt) = read_request(&frame)?;
    let action = act(&image, &state, &prompt).map_err(|err| refusal("internal", err))?;
    Ok(response(&action))
}

/// `text` as a JSON string literal.
fn json_string(text: &str) -> String {
    let mut out = String::from("\"");
    for c in text.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            c if c < ' ' => write!(out, "\\u{:04x}", u32::from(c)).expect("a String takes it"),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// Send the version 1 error body as a text frame, then close with 1011, as openpi does.
fn refuse(ws: &mut WebSocket<TcpStream>, refused: &Refusal) {
    let body = format!(
        "{{\"error\": {{\"code\": {}, \"message\": {}}}}}",
        json_string(refused.code),
        json_string(&refused.message)
    );
    if ws.send(Message::text(body)).is_err() {
        return;
    }
    let reason = "policy server error; the previous frame says why";
    if ws
        .close(Some(CloseFrame {
            code: CloseCode::Error,
            reason: reason.into(),
        }))
        .is_err()
    {
        return;
    }
    // Wait for the client's close frame, which completes the closing handshake, but not forever.
    if ws
        .get_ref()
        .set_read_timeout(Some(Duration::from_secs(5)))
        .is_ok()
    {
        while ws.read().is_ok() {}
    }
}

/// One session: the metadata, then a response (or one error) per request until the close.
fn session(stream: TcpStream) {
    // Each response is one small write: send it now rather than wait to coalesce it (Nagle).
    stream.set_nodelay(true).ok();
    let config = WebSocketConfig::default()
        .max_message_size(Some(MAX_FRAME_BYTES))
        .max_frame_size(Some(MAX_FRAME_BYTES));
    let Ok(mut ws) = tungstenite::accept_with_config(stream, Some(config)) else {
        return;
    };
    if ws.send(Message::binary(encode(&metadata()))).is_err() {
        return;
    }
    // A read error ends the session: the client closed the connection, or it dropped.
    while let Ok(message) = ws.read() {
        if matches!(
            message,
            Message::Ping(_) | Message::Pong(_) | Message::Close(_)
        ) {
            continue; // tungstenite answers pings and closes on the next read
        }
        match answer(message) {
            Ok(reply) => {
                if ws.send(Message::binary(reply)).is_err() {
                    return;
                }
            }
            Err(refused) => return refuse(&mut ws, &refused),
        }
    }
}

/// `(host, port)` from the command line, or the message to exit with.
fn parse_args(mut args: impl Iterator<Item = String>) -> Result<(String, u16), String> {
    let (mut host, mut port) = (String::from("127.0.0.1"), 8000);
    while let Some(flag) = args.next() {
        match flag.as_str() {
            "--host" => host = args.next().ok_or(USAGE)?,
            "--port" => port = args.next().and_then(|p| p.parse().ok()).ok_or(USAGE)?,
            _ => return Err(USAGE.to_owned()),
        }
    }
    Ok((host, port))
}

fn main() {
    let (host, port) = parse_args(env::args().skip(1)).unwrap_or_else(|usage| {
        eprintln!("{usage}");
        process::exit(2);
    });
    let listener = TcpListener::bind((host.as_str(), port)).unwrap_or_else(|err| {
        eprintln!("cannot bind {host}:{port}: {err}");
        process::exit(1);
    });
    let address = listener
        .local_addr()
        .map_or_else(|_| format!("{host}:{port}"), |a| a.to_string());
    println!("serving the stub policy on ws://{address} (Ctrl-C to stop)");
    for stream in listener.incoming().flatten() {
        thread::spawn(move || session(stream));
    }
}
