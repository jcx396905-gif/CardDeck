$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
& zig c++ -target wasm32-freestanding -Oz -nostdlib -fno-exceptions -fno-rtti '-Wl,--no-entry' '-Wl,--export=init' '-Wl,--export=render' '-Wl,--export=press' '-Wl,--export=loadPage' '-Wl,--export=buffer' '-Wl,--export=menu' '-Wl,--export=tab' '-Wl,--export=focus' '-Wl,--export=saved' -o demo.wasm demo.cpp
if($LASTEXITCODE){exit $LASTEXITCODE}
& python -X utf8 gallery.py
if($LASTEXITCODE){exit $LASTEXITCODE}
