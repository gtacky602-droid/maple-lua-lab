"""Run the existing native Lua mock harness with selected GIL module replacements."""
import sys
from pathlib import Path
from unittest.mock import patch

def staged_runtime(base, patched=None, modules=()):
    outputs=base.parent.parent
    sys.path.insert(0,str(outputs/'maple-native-r393-companion-ai'))
    import verify_readback as harness
    harness.GIL=base
    harness.ROOT=base.parent/'work'/base.stem
    driver=harness.OLD_HARNESS/'verify.py'
    original=Path.read_text
    def prepare(path,*a,**kw):
        source=original(path,*a,**kw)
        if path!=driver: return source
        anchor='ctx=lua.eval('
        assert source.count(anchor)==1
        source=source.replace(anchor,'lua.execute("""\nfunction script:RegisterServerSignalHandler() end\nfunction script:UnregisterServerSignalHandler() end\nfunction game.ServerSignal() local m={} function m:AddInt() end function m:AddIntList() end function m:AddString() end function m:SendSignal() end return m end\n""")\n'+anchor)
        if patched is not None:
            anchor='    lua.execute(code)(ctx)'
            assert source.count(anchor)==1
            source=source.replace(anchor,"    if m in "+repr(tuple(modules))+": code=(Path("+repr(str(patched))+")/(m+'.lua')).read_bytes()\n"+anchor)
        return source
    with patch.object(Path,'read_text',prepare):
        return harness.load()

