import json,sys,cases
r=sorted(map(json.loads,open(sys.argv[1] if len(sys.argv)>1 else 'out.txt')));n=len(cases.X)
print("== claims, first group");
for i,q,t,ns,c,s in r:
    if i<n and c: print(i,q,"| TRUE",t,"|",ns,"=>",s[:230].replace("\n"," / "))
print("== missing true")
for i,q,t,ns,c,s in r:
    if i<n and t and not c: print(i,q,ns,s[:150])
print("== neither quote nor silence?")
for i,q,t,ns,c,s in r:
    if i<n and not c and " says:" not in s: print(i,q,ns,"=>",s[:170].replace("\n"," / "))
print("== group2")
for i,q,t,ns,c,s in r:
    if i>=n: print(i,q,"| TRUE",t,"|",ns,"=>",s[:230].replace("\n"," / "))
