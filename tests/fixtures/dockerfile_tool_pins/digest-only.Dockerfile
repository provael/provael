# The pin main carried until 11 December 2026: a digest alone, with no version an audit could read.
FROM ghcr.io/astral-sh/uv@sha256:0b074d1ae15f5c3f1861354917d356e5afbd5a4c53c1190e81ad2f2add46e45b AS build
RUN uv --version
