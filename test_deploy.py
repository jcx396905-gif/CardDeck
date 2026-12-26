"""Test the backup/write/restore transaction in memory, never using a serial port."""
import tempfile, os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import deploy as d

def test():
    original=bytes(range(256))*(d.SIZE//256)
    flash=bytearray(original)
    dev=SimpleNamespace(device='SIM',serial_number='SIMULATOR')
    def fake(port,cmd,*args):
        assert port=='SIM'
        print('SIM',cmd)
        if cmd=='flash-id':return 'Detected flash size: 8MB'
        offset,path=args[0],Path(args[-1])
        assert offset=='0'
        if cmd=='read-flash':path.write_bytes(flash)
        elif cmd=='write-flash':
            data=path.read_bytes()
            flash[:len(data)]=data
        elif cmd=='verify-flash':
            data=path.read_bytes()
            assert flash[:len(data)]==data
        else:raise AssertionError(cmd)
    with tempfile.TemporaryDirectory(dir='.') as tmp,patch.object(d,'ROOT',Path(tmp)),patch.object(d,'ports',return_value=[dev]),patch.object(d,'tool',fake),patch('builtins.input',side_effect=['YES','WRITE','YES','0','WRITE']),patch('deploy.time.strftime',side_effect=['A','B']):
        (Path(tmp)/'CardDeck.sha256').write_text(d.sha(d.IMAGE))
        print('BASELINE (simulation): 8 MiB test fixture')
        d.main('install')
        assert flash[:d.IMAGE.stat().st_size]==d.IMAGE.read_bytes()
        print('MODIFIED (simulation): merged bootloader + app, backup verified')
        d.main('restore')
        assert flash==original
        print('ROLLBACK (simulation): all 8388608 bytes match fixture')
if __name__=='__main__':test()
