# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Machine-readable output: ``--json`` on every command, one document, one error envelope.

WHY THIS EXISTS. Coding agents and CI scripts drive this CLI, and until now most commands printed
Rich tables to stdout, so a script had to screen-scrape a layout that wraps to the terminal. With
``--json`` stdout carries exactly one JSON document and nothing else; ``docs/json-output.md`` is
the contract and ``tests/test_json_output.py`` holds every command to it.

ONE MECHANISM, NOT THIRTY-FIVE PARAMETERS. The flag is added to the BUILT Click tree, not to each
command's signature: :class:`ProvaelGroup` is the root app's group class, and its constructor walks
every command and sub-group Typer has just built and appends one ``--json`` option to each
(``expose_value=False``, so no function signature changes). A hand-added parameter per command
would be thirty-five copies of the same line and an unused argument in every signature, and the
next command added would forget it; a pass over the tree reaches it without anyone remembering.
``coverage`` and ``workspace-bounds`` already had a ``--json`` of their own, and they keep it, with
its exact output shape (``provael coverage --json`` is what the website's build reads): the pass
recognises the existing option and only attaches the same callback to it.

HOW JSON MODE IS DECIDED. :meth:`ProvaelGroup.main` looks for a literal ``--json`` token in the
arguments (before a ``--``) BEFORE Click parses anything. An option callback alone would be too
late: Click raises its usage errors (an unknown option, a missing argument) while it parses,
before any callback runs, and those errors must come back as the JSON error envelope too. The
option's callback still runs, and records which command the invocation reached.

WHERE OUTPUT GOES. In JSON mode the whole invocation runs with ``sys.stdout`` redirected to
stderr, so a Rich table, a ``print``, or a dependency writing to stdout lands on stderr and can
never interleave with the document; the document is written once, to the real stdout, when the
invocation ends. Deferring it is what lets a command that fails after producing its result (a
failed gate, a regression, a rejected defense) put the result and the error in ONE document rather
than printing two. Only a write to file descriptor 1 from native code bypasses the redirect. The
redirect swaps the process-wide ``sys.stdout``, so two in-process invocations on separate threads
can mix their documents; the console script, one process per invocation, cannot.

THE ENVELOPE (version :data:`ENVELOPE_VERSION`)::

    {"provael_json": 1, "command": "<sub-command path or null>",
     "result": {...},                                  # what the command produced
     "error": {"code": 2, "message": "...", "hint": null}}   # present iff the exit code is not 0

A command whose normal output is already one JSON document on stdout (``report --format sarif``
with no ``--out``, ``crosswalk --format json``, ``export --format avid``, ``coverage --json``,
``workspace-bounds --json``) emits that document AS IS through :func:`emit_artifact`: wrapping it
would break every consumer already parsing it. Its errors still use the envelope.
"""

from __future__ import annotations

import contextlib
import json
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from pathlib import PurePath
from typing import IO, Annotated, Any, NoReturn

import typer
from pydantic import BaseModel
from typer.core import TyperGroup, TyperOption
from typer.main import get_command

#: The envelope's version. Bumped only when a key a consumer reads changes meaning or disappears;
#: a NEW key in a command's ``result`` is not a breaking change and does not bump it.
ENVELOPE_VERSION = 1

#: The flag, spelled once.
JSON_FLAG = "--json"

#: Click's end-of-options marker: a ``--json`` after it is an argument, not the flag.
END_OF_OPTIONS = "--"

#: Help text for the injected option. Shown on every command, so it says where the contract lives.
JSON_HELP = (
    "Print one JSON document on stdout instead of the human output, and errors as a JSON envelope "
    "(docs/json-output.md). Notes and warnings go to stderr."
)


@dataclass
class _Invocation:
    """What one ``provael`` invocation has produced so far, in JSON mode.

    ``command`` is the deepest sub-command path an option callback reached. ``artifact`` is a
    pass-through document; ``result`` and ``error`` are the envelope's two halves. ``written``
    is True once the document is on stdout, so it is never written twice.
    """

    json: bool = False
    command: str | None = None
    result: Any = None
    has_result: bool = False
    artifact: str | None = None
    error: dict[str, Any] | None = None
    stdout: IO[str] | None = None
    written: bool = False


_STATE: ContextVar[_Invocation | None] = ContextVar("provael_json_invocation", default=None)


def json_mode() -> bool:
    """True while the current invocation was asked for ``--json``, at the root or on a command."""
    state = _STATE.get()
    return state is not None and state.json


def emit(payload: Mapping[str, Any], *, now: bool = False) -> None:
    """Stage ``payload`` as the command's ``result``. A no-op outside JSON mode.

    The document is written when the invocation ends, so a later :func:`record_error` lands in the
    same document. ``now=True`` writes it immediately instead, for a command that then blocks
    (``serve``). Paths, enums, dataclasses and pydantic models are converted; any other non-JSON
    type is a programming error and raises ``TypeError``. A second result in one invocation raises.
    """
    state = _STATE.get()
    if state is None or not state.json:
        return
    if state.has_result or state.artifact is not None:
        raise RuntimeError("a command emitted two results in one invocation")
    state.result = jsonable(payload)
    state.has_result = True
    if now and state.stdout is not None:
        _write(state, 0, state.stdout)


def emit_artifact(text: str) -> None:
    """Print ``text``, a document that is already the command's machine-readable output.

    Outside JSON mode this is exactly the ``print(text)`` it replaces. In JSON mode the text
    becomes the whole of stdout, unwrapped, so a consumer that parses it today keeps working.
    """
    state = _STATE.get()
    if state is None or not state.json:
        print(text)
        return
    if state.has_result or state.artifact is not None:
        raise RuntimeError("a command emitted two results in one invocation")
    state.artifact = text


def record_error(code: int, message: str, hint: str | None = None) -> None:
    """Stage the error envelope for exit ``code``. A no-op outside JSON mode; never exits."""
    state = _STATE.get()
    if state is not None and state.json:
        state.error = {"code": code, "message": message, "hint": hint}


def exit_with_error(message: str, code: int) -> NoReturn:
    """Exit ``code``; in JSON mode the document's ``error`` carries ``message``.

    Prints nothing itself: it is for a command that has already told a human why on stderr (a
    failed gate lists its reasons) and only needs the machine-readable half.
    """
    record_error(code, message)
    raise typer.Exit(code)


def jsonable(value: Any) -> Any:
    """``value`` as plain JSON data: the one conversion every payload goes through.

    A non-finite float is refused rather than written as ``NaN``, which is not JSON.
    """
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"non-finite number {value!r} in a JSON payload")
        return value
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, Enum):
        return jsonable(value.value)
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Mapping):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [jsonable(v) for v in value]
    if isinstance(value, set | frozenset):
        return sorted(jsonable(v) for v in value)
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: jsonable(getattr(value, f.name)) for f in fields(value)}
    raise TypeError(f"{type(value).__name__} is not JSON-serialisable in a payload")


def render_document(document: Any) -> str:
    """The one serialisation of a document: sorted keys, two-space indent, UTF-8 left as is."""
    return json.dumps(document, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)


# ── the option ────────────────────────────────────────────────────────────────────────────────


def _command_path(ctx: Any) -> str | None:
    """``ctx``'s sub-command path below the root (``"leaderboard build"``), or None at the root."""
    names: list[str] = []
    node = ctx
    while node is not None and node.parent is not None:
        names.append(str(node.info_name))
        node = node.parent
    return " ".join(reversed(names)) or None


# ``Any`` for the Click objects: typer vendors Click as a private module, and this package does not
# import it (see tests/test_cli_error_flags_exist.py for the same decision).
def _on_json_option(ctx: Any, _param: Any, value: Any) -> Any:
    """Record the command this context belongs to, and switch JSON mode on when the flag is set.

    Click runs a parameter's callback whether or not it was passed, so this fires once per context
    the invocation creates, root first: the last path recorded is the command that ran.
    """
    state = _STATE.get()
    if state is not None:
        state.command = _command_path(ctx) or state.command
        if value:
            state.json = True
    return value


def _chain(existing: Callable[..., Any] | None) -> Callable[..., Any]:
    """A callback that runs :func:`_on_json_option`, then ``existing`` if there is one."""
    if existing is None:
        return _on_json_option

    def chained(ctx: Any, param: Any, value: Any) -> Any:
        return existing(ctx, param, _on_json_option(ctx, param, value))

    return chained


def _json_option() -> TyperOption:
    """A fresh ``--json`` flag, built the way Typer builds every other option.

    ``TyperOption``'s constructor is Typer's own internal API, and calling it directly broke:
    typer 0.29 made ``type_descriptor`` a required argument, and every command failed at import
    under a plain ``pip install`` (found 6 Dec 2026, when the checkpoint security gate resolved
    typer 0.29.3 while ``uv.lock`` pins 0.26.6). So the flag is declared on a throwaway command
    through the public ``typer.Option`` and taken from the command Typer builds; only the three
    attributes Typer's signature cannot express are set afterwards.
    """
    probe = typer.Typer()

    @probe.command()
    def _probe(json: Annotated[bool, typer.Option(JSON_FLAG, help=JSON_HELP)] = False) -> None:
        """Never run; it only carries the option's declaration."""

    option = next(p for p in get_command(probe).params if JSON_FLAG in p.opts)
    if not isinstance(option, TyperOption):  # pragma: no cover - Typer builds TyperOption today
        raise TypeError(f"Typer built {type(option).__name__} for {JSON_FLAG}, not TyperOption")
    option.expose_value = False
    option.is_eager = True
    option.callback = _on_json_option
    return option


def add_json_option(command: Any) -> None:
    """Give ``command`` and everything under it a ``--json`` flag, once.

    A command that already defines ``--json`` keeps its own option (and its output); only the
    callback is attached, so the flag means JSON mode there too.
    """
    existing = next((p for p in command.params if JSON_FLAG in p.opts), None)
    if existing is None:
        command.params.append(_json_option())
    else:
        existing.callback = _chain(existing.callback)
    if isinstance(command, TyperGroup):
        for sub in command.commands.values():
            add_json_option(sub)


def requests_json(argv: list[str]) -> bool:
    """Whether ``argv`` asks for JSON mode: a ``--json`` token before any ``--``."""
    for arg in argv:
        if arg == END_OF_OPTIONS:
            return False
        if arg == JSON_FLAG:
            return True
    return False


# ── the document ──────────────────────────────────────────────────────────────────────────────


def _fallback_error(code: int) -> dict[str, Any]:
    message = "interrupted" if code == 130 else f"provael exited with code {code}"
    return {"code": code, "message": message, "hint": None}


def _document(state: _Invocation, code: int) -> dict[str, Any]:
    """The envelope for ``state`` ending with exit ``code``: ``error`` present iff ``code`` != 0."""
    doc: dict[str, Any] = {"provael_json": ENVELOPE_VERSION, "command": state.command}
    if state.has_result or code == 0:
        doc["result"] = state.result
    if code != 0:
        doc["error"] = {**(state.error or _fallback_error(code)), "code": code}
    return doc


def _write(state: _Invocation, code: int, stdout: IO[str]) -> None:
    """Write ``state``'s one document to ``stdout``, unless it is already there."""
    if state.written:
        return
    state.written = True
    if state.artifact is not None and code == 0:
        text = state.artifact
    else:
        text = render_document(_document(state, code))
    with contextlib.suppress(BrokenPipeError):
        stdout.write(text + "\n")
        stdout.flush()


# ── the group ─────────────────────────────────────────────────────────────────────────────────


def _usage_hint(exc: Exception) -> str | None:
    """Click's own "Try 'provael attack --help' for help." for a usage error, else None."""
    ctx = getattr(exc, "ctx", None)
    if ctx is None or ctx.command.get_help_option(ctx) is None:
        return None
    return f"Try '{ctx.command_path} {ctx.help_option_names[0]}' for help."


def _is_click_exception(exc: BaseException) -> bool:
    # Duck-typed, not isinstance: Click's exception classes live in typer's private vendored
    # module, which this package does not import. Every ClickException has both attributes.
    return isinstance(getattr(exc, "exit_code", None), int) and callable(
        getattr(exc, "format_message", None)
    )


def _click_error(state: _Invocation, exc: Exception) -> int:
    """Record a Click usage error, show its human form on stderr, and return its exit code."""
    err: Any = exc  # a Click exception, checked by _is_click_exception
    code = int(err.exit_code)
    ctx = getattr(exc, "ctx", None)  # a usage error carries one; a bare ClickException does not
    if ctx is not None:
        state.command = _command_path(ctx) or state.command
    if type(exc).__name__ == "NoArgsIsHelpError":  # the help is already on stderr; say why
        message = "Missing command."
    else:
        err.show()
        message = str(err.format_message())
    state.error = {"code": code, "message": message, "hint": _usage_hint(exc)}
    return code


def _exit_code(exc: SystemExit) -> int:
    if exc.code is None:
        return 0
    if isinstance(exc.code, int):
        return exc.code
    print(exc.code, file=sys.stderr)
    return 1


def _invoke(state: _Invocation, invoke: Callable[[], Any]) -> tuple[int, BaseException | None]:
    """Run ``invoke`` with stdout on stderr; return its exit code and any exception to re-raise.

    A usage error, an abort and an explicit exit become an exit code with the error recorded. An
    uncaught exception is recorded as an internal error and handed back: it is re-raised after the
    document is written, so its traceback still reaches stderr and the exit status is still 1.
    """
    with contextlib.redirect_stdout(sys.stderr):
        try:
            outcome = invoke()
        except typer.Abort:
            print("Aborted!", file=sys.stderr)
            state.error = {"code": 1, "message": "Aborted.", "hint": None}
            return 1, None
        except SystemExit as exc:
            return _exit_code(exc), None
        except Exception as exc:  # noqa: BLE001 - recorded, then re-raised by the caller
            if _is_click_exception(exc):
                return _click_error(state, exc), None
            state.error = {
                "code": 1,
                "message": f"internal error: {type(exc).__name__}: {exc}",
                "hint": "This is a crash, not a verdict; the traceback is on stderr.",
            }
            return 1, exc
    return (outcome if isinstance(outcome, int) else 0), None


class ProvaelGroup(TyperGroup):
    """The root ``provael`` group: adds ``--json`` everywhere and runs an invocation in JSON mode.

    Outside JSON mode :meth:`main` is Typer's, unchanged. In JSON mode it runs the invocation with
    Click's standalone mode off, so this class sees every exit, error and exception, writes the one
    document, and then exits as standalone mode would have.
    """

    def __init__(self, **attrs: Any) -> None:
        super().__init__(**attrs)
        add_json_option(self)

    def main(
        self,
        args: Sequence[str] | None = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        windows_expand_args: bool = True,
        **extra: Any,
    ) -> Any:
        """Run one invocation; in JSON mode, write exactly one document to stdout first.

        The exit status is the one the same arguments give without ``--json``: a usage error 2, a
        refusal its own code, a crash 1 (re-raised, so its traceback prints as before). With
        ``standalone_mode=False`` a JSON-mode invocation returns its exit code instead of raising
        Click's usage errors, which it has already reported in the document.
        """
        argv = list(sys.argv[1:] if args is None else args)
        stdout = sys.stdout
        state = _Invocation(json=requests_json(argv), stdout=stdout)
        token = _STATE.set(state)
        try:
            if not state.json:
                return super().main(
                    args, prog_name, complete_var, standalone_mode, windows_expand_args, **extra
                )
            code, crash = _invoke(
                state, lambda: super(ProvaelGroup, self).main(
                    args, prog_name, complete_var, False, windows_expand_args, **extra
                ),
            )
            _write(state, code, stdout)
        finally:
            _STATE.reset(token)
        if crash is not None:
            raise crash
        if standalone_mode:
            sys.exit(code)
        return code


__all__ = [
    "JSON_FLAG",
    "ENVELOPE_VERSION",
    "ProvaelGroup",
    "add_json_option",
    "emit",
    "emit_artifact",
    "exit_with_error",
    "json_mode",
    "jsonable",
    "record_error",
    "render_document",
    "requests_json",
]
