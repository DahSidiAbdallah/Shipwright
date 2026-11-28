import re
src=open('/home/claude/shipwright/soh/src/code/z_map_data.c').read()
src=re.sub(r'//.*','',src); src=re.sub(r'/\*.*?\*/','',src,flags=re.S)
FL={'F_NA':0,'F_8F':1,'F_7F':2,'F_6F':3,'F_5F':4,'F_4F':5,'F_3F':6,'F_2F':7,'F_1F':8,'F_B1':9,'F_B2':10,'F_B3':11,'F_B4':12,'F_B5':13,'F_B6':14,'F_B7':15,'F_B8':16}
D={}
for m in re.finditer(r'static\s+\w+\s+(s\w+)(\[[^=]*)=\s*(\{.*?\});',src,re.S):
    body=m.group(3)
    for k,v in FL.items(): body=re.sub(r'\b%s\b'%k,str(v),body)
    body=re.sub(r'(\d+\.\d*|\d+)f\b',r'\1',body).replace('{','[').replace('}',']')
    D[m.group(1)]=eval(body)
for k in ('sSwitchFromRoom','sSwitchFromFloor','sSwitchToRoom'):
    D[k]=[(row+[0]*51)[:51] for row in D[k]]
for k in ('sRoomCompassOffsetX','sRoomCompassOffsetY'):
    D[k]=[(row+[0]*44)[:44] for row in D[k]]
D['sRoomPalette']=[(row+[0]*32)[:32] for row in D['sRoomPalette']]
