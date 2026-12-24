import sys,json,soundfile as sf
from kokoro_onnx import Kokoro
d=sys.argv[1];k=Kokoro(d+'/tts/kokoro.onnx',d+'/tts/voices.bin')
L=json.load(open(d+'/vo.json'))
for i,t in enumerate(L,1):
    t=t[0] if isinstance(t,list) else t; s,sr=k.create(t,voice='af_heart',speed=0.98,lang='en-us');sf.write(f'{d}/vo/s{i}.wav',s,sr);print(i,round(len(s)/sr,2))
