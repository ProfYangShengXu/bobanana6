import json, sys, glob, os

srcs = {
 "baidu3": "_shell/tool-call_00_ET_n1YXUQMI2gAz1-10173-50eb82-0003.txt",
 "baidu4": "_shell/tool-call_01_ET_SIXu6Kq6OEqoQ-10173-50eb82-0004.txt",
}
out = open("flat.txt", "w")
for k, p in srcs.items():
    if not os.path.exists(p):
        continue
    d = json.load(open(p))
    for ln in d["lines"]:
        out.write("%s:%d\t%s\n" % (k, ln["line"], ln["text"]))
out.close()
print("done")
