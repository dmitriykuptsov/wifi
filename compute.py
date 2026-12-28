N=12

def f(x):
	S=1540*8
	tn=9*10**(-6)
	tc=292*10**(-6)
	ts=322*10**(-6)

	pt=2/(x+1)
	pn=(1-pt)**N
	ps=N*(1-pt)**(N-1)
	pc=1-ps-pn

	return S*ps/(ps*ts+pc*tc+pn*tn)

max = 0
opt = 0
pt = 0
delta = 0.001
while pt < 1:
	pt += delta
	if f(pt) > max:
		opt = pt
		max = f(pt)

print(opt)
print(2/(opt)-1)

ECW=58

pc=2/(ECW+1)
N=50
pn=(1-pt)**N
ps=N*pt*(1-pt)**(N-1)
pc=1-ps-pn
k=7
v=(ECW+1/(2*(2-pc)))*(2*(2-pc)*(1-pc**k))
CWmin=16

deleta = 0.01
r = 1.0
