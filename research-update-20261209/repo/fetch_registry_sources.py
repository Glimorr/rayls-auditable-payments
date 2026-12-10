import pathlib, json, subprocess, hashlib
p=pathlib.Path(__file__).resolve().parent/'evidence/20261209T092950Z'
for n,m in json.loads((p/'source-manifest.json').read_text()).items():
    data=subprocess.check_output(['curl','-fsS','--max-time','30',m['url']])
    actual=hashlib.sha256(data).hexdigest()
    print(n, 'snapshot hash match' if actual==m['sha256'] else 'snapshot changed; compare source and runtime bytecode separately', actual)
    (p/n).write_bytes(data)
