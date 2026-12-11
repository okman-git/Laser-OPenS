import os
WORK=os.environ.get("LASEROPS_WORK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work"))
import dnfile, struct, UnityPy, json, sys
pe=dnfile.dnPE(os.path.join(WORK,"Assembly-CSharp.dll"))
md=pe.net.mdtables
tds=list(md.TypeDef)
byname={}
for i,t in enumerate(tds): byname.setdefault(str(t.TypeName),[]).append((i+1,t))
# SerializeField attribute detection
sf=set()
for ca in md.CustomAttribute:
    try:
        ctor=ca.Type.row
        cls=ctor.Class.row
        if str(getattr(cls,'TypeName',''))=='SerializeField' and ca.Parent.table.name=='Field': sf.add(ca.Parent.row_index)
    except: pass
def rd_comp(b,i):
    x=b[i]
    if x&0x80==0: return x,i+1
    if x&0xC0==0x80: return ((x&0x3f)<<8)|b[i+1],i+2
    return ((x&0x1f)<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3],i+4
def typeref(b,i):
    v,i=rd_comp(b,i); tag=v&3; idx=v>>2
    tbl={0:'TypeDef',1:'TypeRef',2:'TypeSpec'}[tag]
    row=getattr(md,tbl)[idx-1]
    nm=str(getattr(row,'TypeName','spec'))
    return (tbl,nm,idx),i
def parse_type(b,i):
    e=b[i]; i+=1
    prim={0x02:'bool',0x03:'char',0x04:'i1',0x05:'u1',0x06:'i2',0x07:'u2',0x08:'i4',0x09:'u4',0x0a:'i8',0x0b:'u8',0x0c:'f4',0x0d:'f8',0x0e:'string',0x1c:'object'}
    if e in prim: return prim[e],i
    if e in (0x11,0x12):
        r,i=typeref(b,i); return ('vt' if e==0x11 else 'cls',r[1],r[0]),i
    if e==0x1d:
        t,i=parse_type(b,i); return ('arr',t),i
    if e==0x15:
        g,i=parse_type(b,i); n,i=rd_comp(b,i); args=[]
        for _ in range(n): a,i=parse_type(b,i); args.append(a)
        return ('gen',g,args),i
    return ('?',e),i
fowner={}
for ti,t in enumerate(tds):
    for f in t.FieldList: fowner[f.row_index]=ti
def is_enum(name):
    for _,t in byname.get(name,[]):
        ext=t.Extends.row if t.Extends else None
        if ext is not None and str(getattr(ext,'TypeName',''))=='Enum': return True
    return False
def fields_of(name):
    lst=byname.get(name)
    if not lst: return []
    _,t=lst[0]
    out=[]
    ext=t.Extends.row if t.Extends else None
    if ext is not None and t.Extends.table.name=='TypeDef':
        bn=str(ext.TypeName)
        if bn not in ('MonoBehaviour','ScriptableObject','Object'): out+=fields_of(bn)
    for f in t.FieldList:
        r=f.row; fl=r.Flags
        static=fl.fdStatic; lit=fl.fdLiteral; ns=fl.fdNotSerialized
        pub=fl.fdPublic
        if static or lit or ns: continue
        if not (pub or f.row_index in sf): continue
        sig=r.Signature.value; ty,_=parse_type(sig,1)
        out.append((str(r.Name),ty))
    return out
class R:
    def __init__(s,b,o=0): s.b=b; s.o=o
    def al(s): s.o=(s.o+3)&~3
    def i4(s): v=struct.unpack_from('<i',s.b,s.o)[0]; s.o+=4; return v
    def f4(s): v=struct.unpack_from('<f',s.b,s.o)[0]; s.o+=4; return round(v,4)
    def str_(s): n=s.i4(); v=s.b[s.o:s.o+n].decode('utf8','replace'); s.o+=n; s.al(); return v
UNITY_STRUCTS={'Vector2':'ff','Vector3':'fff','Color':'ffff','Vector4':'ffff','Rect':'ffff'}
def rv(r,ty,depth=0):
    if ty=='bool': v=r.b[r.o]!=0; r.o+=1; r.al(); return v
    if ty in('u1','i1'): v=r.b[r.o]; r.o+=1; r.al(); return v
    if ty in('i2','u2','char'): v=struct.unpack_from('<h',r.b,r.o)[0]; r.o+=2; r.al(); return v
    if ty in('i4','u4'): return r.i4()
    if ty=='i8': v=struct.unpack_from('<q',r.b,r.o)[0]; r.o+=8; return v
    if ty=='f4': return r.f4()
    if ty=='f8': v=struct.unpack_from('<d',r.b,r.o)[0]; r.o+=8; return v
    if ty=='string': return r.str_()
    if ty[0]=='arr' or (ty[0]=='gen' and ty[1][1]=='List`1'):
        et=ty[1] if ty[0]=='arr' else ty[2][0]
        n=r.i4()
        if n<0 or n>5000: raise ValueError('bad count %d'%n)
        if et in ('u1','bool','i1'):
            v=list(r.b[r.o:r.o+n]); r.o+=n; r.al(); return v
        return [rv(r,et,depth+1) for _ in range(n)]
    if ty[0] in('vt','cls'):
        nm=ty[1]
        if nm in UNITY_STRUCTS: return [r.f4() for _ in UNITY_STRUCTS[nm]]
        if is_enum(nm): return r.i4()
        if ty[2]=='TypeRef':  # unity object ref or external
            if nm in ('GameObject','Sprite','Texture2D','Material','AudioClip','Transform','TMP_FontAsset','Font','Object','Texture','MonoBehaviour','ScriptableObject') or True:
                fid=r.i4(); pid=struct.unpack_from('<q',r.b,r.o)[0]; r.o+=8; return f'<ref {nm}>'
        lst=byname.get(nm)
        if lst:
            _,t=lst[0]; ext=t.Extends.row if t.Extends else None
            en=str(getattr(ext,'TypeName','')) if ext is not None else ''
            if en in ('MonoBehaviour','ScriptableObject'):
                r.i4(); r.o+=8; return f'<ref {nm}>'
            return {fn:rv(r,ft,depth+1) for fn,ft in fields_of(nm)}
        return f'<?{nm}>'
    return f'<?{ty}>'
def load():
    env=UnityPy.load(os.path.join(WORK,'unitydata')); out={}
    for o in env.objects:
        if o.type.name!='MonoBehaviour': continue
        raw=o.get_raw_data()
        n=struct.unpack_from('<I',raw,28)[0]
        if not 0<n<100: continue
        name=raw[32:32+n].decode()
        try: cls=o.read().m_Script.read().m_ClassName
        except: cls=None
        out[name]=(cls,raw)
    return out
