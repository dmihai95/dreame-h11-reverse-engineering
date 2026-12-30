#!/usr/bin/env python3
# Minimal but complete MCS-51 (8051) disassembler.
import sys

SFR = {0x80:"P0",0x81:"SP",0x82:"DPL",0x83:"DPH",0x87:"PCON",0x88:"TCON",0x89:"TMOD",
0x8A:"TL0",0x8B:"TL1",0x8C:"TH0",0x8D:"TH1",0x90:"P1",0x98:"SCON",0x99:"SBUF",
0xA0:"P2",0xA8:"IE",0xB0:"P3",0xB8:"IP",0xD0:"PSW",0xE0:"ACC",0xF0:"B"}

def dname(b):
    return SFR.get(b, "0x%02x"%b)

# opcode table: op -> (template, length)
# placeholders: {i8}=#imm, {d}=direct, {b}=bit, {r}=rel-target, {a16}, {a11}, Rn handled by low nibble
T = {}
def reg_group(base, tmpl, length):
    for n in range(8):
        T[base+n] = (tmpl.replace("Rn","R%d"%n), length)

T[0x00]=("NOP",1); T[0x02]=("LJMP {a16}",3); T[0x03]=("RR A",1); T[0x04]=("INC A",1)
T[0x05]=("INC {d}",2); T[0x06]=("INC @R0",1); T[0x07]=("INC @R1",1); reg_group(0x08,"INC Rn",1)
T[0x10]=("JBC {b},{r}",3); T[0x12]=("LCALL {a16}",3); T[0x13]=("RRC A",1); T[0x14]=("DEC A",1)
T[0x15]=("DEC {d}",2); T[0x16]=("DEC @R0",1); T[0x17]=("DEC @R1",1); reg_group(0x18,"DEC Rn",1)
T[0x20]=("JB {b},{r}",3); T[0x22]=("RET",1); T[0x23]=("RL A",1); T[0x24]=("ADD A,#{i8}",2)
T[0x25]=("ADD A,{d}",2); T[0x26]=("ADD A,@R0",1); T[0x27]=("ADD A,@R1",1); reg_group(0x28,"ADD A,Rn",1)
T[0x30]=("JNB {b},{r}",3); T[0x32]=("RETI",1); T[0x33]=("RLC A",1); T[0x34]=("ADDC A,#{i8}",2)
T[0x35]=("ADDC A,{d}",2); T[0x36]=("ADDC A,@R0",1); T[0x37]=("ADDC A,@R1",1); reg_group(0x38,"ADDC A,Rn",1)
T[0x40]=("JC {r}",2); T[0x42]=("ORL {d},A",2); T[0x43]=("ORL {d},#{i8b}",3); T[0x44]=("ORL A,#{i8}",2)
T[0x45]=("ORL A,{d}",2); T[0x46]=("ORL A,@R0",1); T[0x47]=("ORL A,@R1",1); reg_group(0x48,"ORL A,Rn",1)
T[0x50]=("JNC {r}",2); T[0x52]=("ANL {d},A",2); T[0x53]=("ANL {d},#{i8b}",3); T[0x54]=("ANL A,#{i8}",2)
T[0x55]=("ANL A,{d}",2); T[0x56]=("ANL A,@R0",1); T[0x57]=("ANL A,@R1",1); reg_group(0x58,"ANL A,Rn",1)
T[0x60]=("JZ {r}",2); T[0x62]=("XRL {d},A",2); T[0x63]=("XRL {d},#{i8b}",3); T[0x64]=("XRL A,#{i8}",2)
T[0x65]=("XRL A,{d}",2); T[0x66]=("XRL A,@R0",1); T[0x67]=("XRL A,@R1",1); reg_group(0x68,"XRL A,Rn",1)
T[0x70]=("JNZ {r}",2); T[0x72]=("ORL C,{b}",2); T[0x73]=("JMP @A+DPTR",1); T[0x74]=("MOV A,#{i8}",2)
T[0x75]=("MOV {d},#{i8b}",3); T[0x76]=("MOV @R0,#{i8}",2); T[0x77]=("MOV @R1,#{i8}",2); reg_group(0x78,"MOV Rn,#{i8}",2)
T[0x80]=("SJMP {r}",2); T[0x82]=("ANL C,{b}",2); T[0x83]=("MOVC A,@A+PC",1); T[0x84]=("DIV AB",1)
T[0x85]=("MOV {d2},{d}",3); T[0x86]=("MOV {d},@R0",2); T[0x87]=("MOV {d},@R1",2); reg_group(0x88,"MOV {d},Rn",2)
T[0x90]=("MOV DPTR,#{a16}",3); T[0x92]=("MOV {b},C",2); T[0x93]=("MOVC A,@A+DPTR",1); T[0x94]=("SUBB A,#{i8}",2)
T[0x95]=("SUBB A,{d}",2); T[0x96]=("SUBB A,@R0",1); T[0x97]=("SUBB A,@R1",1); reg_group(0x98,"SUBB A,Rn",1)
T[0xA0]=("ORL C,/{b}",2); T[0xA2]=("MOV C,{b}",2); T[0xA3]=("INC DPTR",1); T[0xA4]=("MUL AB",1)
T[0xA5]=("?A5",1); T[0xA6]=("MOV @R0,{d}",2); T[0xA7]=("MOV @R1,{d}",2); reg_group(0xA8,"MOV Rn,{d}",2)
T[0xB0]=("ANL C,/{b}",2); T[0xB2]=("CPL {b}",2); T[0xB3]=("CPL C",1); T[0xB4]=("CJNE A,#{i8},{r}",3)
T[0xB5]=("CJNE A,{d},{r}",3); T[0xB6]=("CJNE @R0,#{i8},{r}",3); T[0xB7]=("CJNE @R1,#{i8},{r}",3); reg_group(0xB8,"CJNE Rn,#{i8},{r}",3)
T[0xC0]=("PUSH {d}",2); T[0xC2]=("CLR {b}",2); T[0xC3]=("CLR C",1); T[0xC4]=("SWAP A",1)
T[0xC5]=("XCH A,{d}",2); T[0xC6]=("XCH A,@R0",1); T[0xC7]=("XCH A,@R1",1); reg_group(0xC8,"XCH A,Rn",1)
T[0xD0]=("POP {d}",2); T[0xD2]=("SETB {b}",2); T[0xD3]=("SETB C",1); T[0xD4]=("DA A",1)
T[0xD5]=("DJNZ {d},{r}",3); T[0xD6]=("XCHD A,@R0",1); T[0xD7]=("XCHD A,@R1",1); reg_group(0xD8,"DJNZ Rn,{r}",2)
T[0xE0]=("MOVX A,@DPTR",1); T[0xE2]=("MOVX A,@R0",1); T[0xE3]=("MOVX A,@R1",1); T[0xE4]=("CLR A",1)
T[0xE5]=("MOV A,{d}",2); T[0xE6]=("MOV A,@R0",1); T[0xE7]=("MOV A,@R1",1); reg_group(0xE8,"MOV A,Rn",1)
T[0xF0]=("MOVX @DPTR,A",1); T[0xF2]=("MOVX @R0,A",1); T[0xF3]=("MOVX @R1,A",1); T[0xF4]=("CPL A",1)
T[0xF5]=("MOV {d},A",2); T[0xF6]=("MOV @R0,A",1); T[0xF7]=("MOV @R1,A",1); reg_group(0xF8,"MOV Rn,A",1)
# AJMP/ACALL (x1/x1 pattern: low nibble 1, opcode&0x1f in {0x01,0x11,...}); handle below
for hi in range(8):
    T[(hi<<5)|0x01]=("AJMP {a11}",2)
    T[(hi<<5)|0x11]=("ACALL {a11}",2)

def disasm(code, base=0, start=0, end=None):
    end = end if end is not None else len(code)
    pc = start
    out=[]
    while pc < end:
        op = code[pc]
        tmpl,length = T.get(op,("DB 0x%02x"%op,1))
        b1 = code[pc+1] if pc+1<len(code) else 0
        b2 = code[pc+2] if pc+2<len(code) else 0
        s = tmpl
        # addr11
        if "{a11}" in s:
            a11 = ((op>>5)<<8)|b1
            tgt = ((pc+2+base)&0xF800)|a11
            s=s.replace("{a11}","0x%04x"%tgt)
        if "{a16}" in s:
            a16=(b1<<8)|b2
            s=s.replace("{a16}","0x%04x"%a16)
        if "{d2}" in s:  # 0x85 MOV dst,src : bytes = src(b1), dst(b2); print dst,src
            s=s.replace("{d2}",dname(b2)).replace("{d}",dname(b1))
        if "{d}" in s:
            s=s.replace("{d}",dname(b1))
        if "{i8b}" in s:  # 3-byte with direct+imm: imm is b2
            s=s.replace("{i8b}","0x%02x"%b2)
        if "{i8}" in s:
            s=s.replace("{i8}","0x%02x"%b1)
        if "{b}" in s:
            s=s.replace("{b}","0x%02x"%b1)
        if "{r}" in s:
            rb = code[pc+length-1]
            rel = rb-256 if rb>127 else rb
            tgt = pc+length+base+rel
            s=s.replace("{r}","0x%04x"%tgt)
        out.append((pc+base, bytes(code[pc:pc+length]), s))
        pc+=length
    return out

if __name__=="__main__":
    f=sys.argv[1]; d=open(f,"rb").read()
    lines=disasm(d)
    with open(sys.argv[2] if len(sys.argv)>2 else "disasm.txt","w") as o:
        for a,bs,s in lines:
            o.write("%04x: %-9s %s\n"%(a,bs.hex(),s))
    print("disassembled %d instructions -> %s"%(len(lines), sys.argv[2] if len(sys.argv)>2 else "disasm.txt"))
