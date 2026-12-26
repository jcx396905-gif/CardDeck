"""Remove local paths from assert messages in distributed firmware."""
from pathlib import Path
Import("env")
for path, alias in ((Path.home(), "/home/builder"), (Path(env.subst("$PROJECT_DIR")), "/CardDeck")):
    env.Append(CCFLAGS=["-fmacro-prefix-map=" + path.as_posix() + "=" + alias])
