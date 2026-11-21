import zipfile,glob,io,csv,pickle,collections,os
def rows(p):
    try:
        z=zipfile.ZipFile(p); t=z.read(z.namelist()[0]).decode()
    except Exception: return []
    return [r for r in csv.reader(io.StringIO(t)) if r and r[0][:1].isdigit()]
FR=collections.defaultdict(list); KL=collections.defaultdict(list)
for p in glob.glob('fr/*.zip'):
    s=os.path.basename(p).rsplit('-',2)[0]
    for r in rows(p): FR[s].append((int(r[0]),float(r[-1])))
for p in glob.glob('kl/*.zip'):
    s=os.path.basename(p).rsplit('-',2)[0]
    for r in rows(p): KL[s].append((int(r[0]),float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[7])))
for d in (FR,KL):
    for s in d: d[s]=sorted(set(d[s]))
pickle.dump((dict(FR),dict(KL)),open('um.pkl','wb'))
print(len(FR),len(KL))
