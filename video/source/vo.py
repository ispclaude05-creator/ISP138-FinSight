import sys,soundfile as sf,numpy as np
from kokoro_onnx import Kokoro
d=sys.argv[1];k=Kokoro(d+'/tts/kokoro.onnx',d+'/tts/voices.bin')
L=["Understanding your finances shouldn't be complicated. Meet FinSight — a smarter way to understand your money.",
"Start by uploading your financial statement. FinSight uses your confirmed financial information to build a clearer picture of your money.",
"Your financial information is transformed into clear, structured insights — helping you understand your financial position, without getting lost in complicated numbers.",
"Go beyond understanding where you stand today. Explore your financial future, and see how different financial scenarios could shape your journey.",
"With transparent calculations and insights based on your confirmed financial information, FinSight makes your financial data easier to understand.",
"Take the first step towards understanding your finances. Get started with FinSight today."]
for i,t in enumerate(L,1):
    s,sr=k.create(t,voice='af_heart',speed=0.98,lang='en-us');sf.write(f'{d}/vo/s{i}.wav',s,sr);print(i,round(len(s)/sr,2))
