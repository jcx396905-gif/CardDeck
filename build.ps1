$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
& pio run -j 8 *> build.log
$rc=$LASTEXITCODE
Get-Content build.log -Tail 16
if($rc){exit $rc}
& python -m esptool --chip esp32s3 merge-bin --flash-mode dio --flash-size 8MB --flash-freq 80m -o CardDeck.bin 0 .pio/build/cardputer/bootloader.bin 0x8000 .pio/build/cardputer/partitions.bin 0xe000 "$HOME/.platformio/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin" 0x10000 .pio/build/cardputer/firmware.bin
if($LASTEXITCODE){exit $LASTEXITCODE}
(Get-FileHash CardDeck.bin).Hash.ToLower() | Set-Content CardDeck.sha256 -Encoding ascii
Get-Content CardDeck.sha256

