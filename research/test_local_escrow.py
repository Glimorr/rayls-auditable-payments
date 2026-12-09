import datetime, hashlib, json, pathlib, subprocess, tempfile, secrets
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
P=pathlib.Path(__file__).resolve().parent
protocol=P/"local-escrow-protocol.json"
spec=json.loads(protocol.read_text())
def run(*args):
    return subprocess.run(["openssl",*map(str,args)],check=True,capture_output=True)
def make_key(d,name):
    k=d/(name+".pem"); pub=d/(name+".pub")
    run("genpkey","-algorithm","ML-KEM-768","-out",k)
    run("pkey","-in",k,"-pubout","-out",pub)
    return k,pub
def encaps(d,pub):
    c=d/"capsule.bin"; ss=d/"secret.bin"
    run("pkeyutl","-encap","-pubin","-inkey",pub,"-out",c,"-secret",ss)
    return c.read_bytes(),ss.read_bytes()
def decaps(d,k,capsule):
    c=d/"decap-input.bin"; s=d/"decap-secret.bin"; c.write_bytes(capsule)
    run("pkeyutl","-decap","-inkey",k,"-in",c,"-secret",s)
    return s.read_bytes()
def key(ss):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b"enygma-audit-view-key-v1").derive(ss)
def flip(b):
    return bytes([b[0]^1])+b[1:]
def recover(ss,env,aad):
    return AESGCM(key(ss)).decrypt(env[:12],env[12:],aad)
def rejected(ss,env,aad):
    try: recover(ss,env,aad); return False
    except InvalidTag: return True
started=datetime.datetime.now(datetime.timezone.utc).isoformat()
rows=[]
for i in range(spec["runs"]):
    with tempfile.TemporaryDirectory() as temp:
        d=pathlib.Path(temp)
        ak,ap=make_key(d,"auditor")
        ok,op=make_key(d,"observer")
        for j in range(spec["samples_per_run"]):
            view=secrets.token_bytes(64)
            c,ss=encaps(d,ap)
            nonce=secrets.token_bytes(12)
            env=nonce+AESGCM(key(ss)).encrypt(nonce,view,c)
            other,_=encaps(d,ap)
            a=decaps(d,ak,c); o=decaps(d,ok,c)
            rows.append({"run":i+1,"sample":j+1,"auditor_recovery":recover(a,env,c)==view,"observer_wrong_key_rejected":rejected(o,env,c),"tampered_ciphertext_rejected":rejected(a,env[:12]+flip(env[12:]),c),"tampered_aad_rejected":rejected(a,env,flip(c)),"mismatched_capsule_rejected":rejected(decaps(d,ak,other),env,other),"plaintext_positive_control":bytes(view)==view,"capsule_bytes":len(c),"envelope_bytes":len(env)})
result={"started_utc":started,"ended_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"protocol_sha256":hashlib.sha256(protocol.read_bytes()).hexdigest(),"script_sha256":hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),"openssl":run("version").stdout.decode().strip(),"rows":rows}
result["summary"]={k:sum(r[k]==v for r in rows) for k,v in spec["expected"].items()}
out=P/"local-escrow-results.json"
with out.open("x") as f: json.dump(result,f,indent=2)
print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2)); print("result",out)

