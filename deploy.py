"""Never flash unless the single S3 download port is confirmed and its backup verifies."""
from pathlib import Path
from serial.tools import list_ports
import sys, time, hashlib, subprocess, os, re, json

ROOT=Path(__file__).resolve().parent
IMAGE=ROOT/'CardDeck.bin'
SIZE=8*1024*1024

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def tool(port,*args):
    cmd=[sys.executable,'-X','utf8','-m','esptool','--chip','esp32s3','--port',port,
         '--baud','460800','--before','no-reset','--after','no-reset',*map(str,args)]
    print('>',subprocess.list2cmdline(cmd),flush=True)
    r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace')
    print(r.stdout[-1500:],flush=True)
    r.check_returncode()
    return r.stdout

def valid_backup(file):
    record=json.loads(file.with_suffix('.json').read_text())
    return file.stat().st_size==SIZE and sha(file)==record['sha256']

def ports():
    return [p for p in list_ports.comports() if (p.vid,p.pid)==(0x303a,0x1001)]

def main(action):
    candidates=ports()
    print('USB download port:',[p.device for p in candidates])
    if len(candidates)!=1:
        sys.exit('请只连接一块普通版 Cardputer。侧拨 OFF，按住 G0 接 USB 数据线，上电后松开。')
    p=candidates[0]
    if action=='check':return
    if not p.serial_number:sys.exit('设备缺少唯一序列号，停止。')
    key=hashlib.sha256(p.serial_number.encode()).hexdigest()[:16]
    folder=ROOT/'backups'/key
    if input(f'确认 {p.device} 是你的普通版 Cardputer？输入 YES 继续 {action}：').strip()!='YES':return
    info=tool(p.device,'flash-id')
    if not re.search(r'Detected flash size:\s*8MB',info,re.I):sys.exit('不是已确认的 8MB Flash。')
    if action=='restore':
        backups=sorted(folder.glob('*.bin'))
        if not backups:sys.exit('没有找到该设备的备份')
        for i,b in enumerate(backups):print(i,b.name)
        i=int(input('输入要恢复的编号（最初版本一般为 0）：'))
        if i<0 or i>=len(backups):sys.exit('编号错误')
        image=backups[i]
        if not valid_backup(image):sys.exit('备份校验失败。')
    else:
        image=IMAGE
        if sha(image)!=(ROOT/'CardDeck.sha256').read_text().strip():sys.exit('固件校验失败。')
    folder.mkdir(exist_ok=True,parents=True)
    backup=folder/(time.strftime('%Y%m%d-%H%M%S')+'.bin')
    if backup.exists():sys.exit('备份已存在，不覆盖。')
    print('正在备份完整 8 MB 并校验，期间请勿断开 USB。',flush=True)
    tmp=backup.with_suffix('.part')
    tool(p.device,'read-flash','0','0x800000',tmp)
    if tmp.stat().st_size!=SIZE:sys.exit('备份不完整。')
    tool(p.device,'verify-flash','0',tmp)
    tmp.rename(backup)
    backup.with_suffix('.json').write_text(json.dumps({'sha256':sha(backup),'device':key},indent=2))
    print('Verified:',backup)
    if action=='backup':return
    if not valid_backup(backup):sys.exit('备份无效。')
    if input('写入将覆盖当前固件。确认输入 WRITE，其余只保留备份：').strip()!='WRITE':return
    current=ports()
    if len(current)!=1 or current[0].device!=p.device or current[0].serial_number!=p.serial_number:
        sys.exit('设备已改变。')
    tool(p.device,'write-flash','0',image)
    tool(p.device,'verify-flash','0',image)
    print('写入校验成功。松开 G0，按 RST 或重新插拔设备。')
if __name__=='__main__':
    os.chdir(ROOT)
    action=sys.argv[1] if len(sys.argv)>1 else 'check'
    if action not in ('install','restore','backup','check'):sys.exit('invalid action')
    main(action)
