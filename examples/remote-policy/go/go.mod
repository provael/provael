// The example/ prefix is Go's reserved name for a module nobody fetches, and the last element
// names the binary `go build` writes: provael-stub-server, as the Rust server's is.
module example/provael-stub-server

go 1.26

require (
	github.com/coder/websocket v1.8.16
	github.com/tinylib/msgp v1.6.5
)

require github.com/philhofer/fwd v1.2.0 // indirect
