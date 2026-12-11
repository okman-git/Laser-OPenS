import os
WORK=os.environ.get("LASEROPS_WORK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work"))
import dnfile, sys, struct
from dncil.cil.body import CilMethodBody
from dncil.cil.body.reader import CilMethodBodyReaderBase
from dncil.clr.token import Token, StringToken, InvalidToken
from dncil.cil.error import MethodBodyFormatError
pe=dnfile.dnPE(os.path.join(WORK,"Assembly-CSharp.dll"))
md=pe.net.mdtables
class R(CilMethodBodyReaderBase):
    def __init__(s,pe,rva): s.pe=pe; s.off=pe.get_offset_from_rva(rva)
    def read(s,n):
        d=s.pe.get_data(s.pe.get_rva_from_offset(s.off),n); s.off+=n; return d
    def tell(s): return s.off
    def seek(s,o): s.off=o; return o
_raw=pe.net.user_strings.__data__
def US(i):
    b=_raw[i]
    if b&0x80==0: ln=b;h=1
    elif b&0xC0==0x80: ln=((b&0x3f)<<8)|_raw[i+1];h=2
    else: ln=((b&0x1f)<<24)|(_raw[i+1]<<16)|(_raw[i+2]<<8)|_raw[i+3];h=4
    return _raw[i+h:i+h+max(ln-1,0)].decode('utf-16le','ignore')
def tokname(tok):
    try:
        if isinstance(tok,StringToken) or (tok.value>>24)==0x70: return '"'+US(tok.value&0xffffff)+'"'
        t=tok.table; r=tok.rid
        tbl={0x06:'MethodDef',0x04:'Field',0x0A:'MemberRef',0x01:'TypeRef',0x02:'TypeDef',0x1B:'TypeSpec',0x2B:'MethodSpec'}.get(t)
        row=getattr(md,tbl)[r-1]
        if tbl=='MethodDef': return 'M:'+owner_of_method(r)+'::'+str(row.Name)
        if tbl=='Field': return 'F:'+owner_of_field(r)+'::'+str(row.Name)
        if tbl=='MemberRef':
            p=row.Class.row
            pn=str(getattr(p,'TypeName',getattr(p,'Name','?'))) if p else '?'
            return 'R:'+pn+'::'+str(row.Name)
        if tbl in('TypeRef','TypeDef'): return 'T:'+str(row.TypeName)
        if tbl=='MethodSpec':
            m=row.Method.row; return 'MS:'+str(m.Name)
        return tbl+str(r)
    except Exception as e: return f'tok{tok.value:x}'
mo={};fo={}
tds=list(md.TypeDef)
for i,t in enumerate(tds):
    nm=str(t.TypeName)
    for m in t.MethodList: mo[m.row_index]=nm
    for f in t.FieldList: fo[f.row_index]=nm
def owner_of_method(r): return mo.get(r,'?')
def owner_of_field(r): return fo.get(r,'?')
def dump(typename, methods=None):
    for t in tds:
        if str(t.TypeName)!=typename: continue
        for mi in t.MethodList:
            m=mi.row
            if methods and str(m.Name) not in methods: continue
            print(f"\n== {typename}::{m.Name}")
            if not m.Rva: continue
            try: body=CilMethodBody(R(pe,m.Rva))
            except Exception as e: print("err",e); continue
            for ins in body.instructions:
                op=ins.operand
                s=tokname(op) if isinstance(op,(Token,StringToken)) else ('' if op is None else str(op))
                print(f"  {ins.offset:04x} {ins.opcode.name} {s}")
def fields(typename):
    consts={}
    for c in md.Constant:
        try:
            if c.Parent.table.name=='Field': consts[c.Parent.row_index]=c.Value
        except: pass
    for t in tds:
        if str(t.TypeName)==typename:
            for f in t.FieldList:
                v=consts.get(f.row_index); v=getattr(v,"value",v); v=int.from_bytes(v,"little",signed=True) if isinstance(v,bytes) and len(v)<=8 else v
                print(f"  {f.row.Name} = {v.hex() if isinstance(v,bytes) else v}")
if __name__=='__main__':
    if sys.argv[1]=='f':
        for n in sys.argv[2:]: print(n); fields(n)
    else: dump(sys.argv[2], sys.argv[3:] or None)
