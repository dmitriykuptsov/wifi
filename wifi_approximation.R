ECW<-c(3:300)
N<-c(2:12)
OECW=c()
for(n in N) {
	S=1540
	ts<-28*10^-6+254*10^-6+10*10^-6+30*10^-6
	tc=28*10^-6+254*10^-6+10*10^-6
	tn<-9*10^-6
	pt=2/(ECW+1)
	pn=(1-pt)^n
	ps=n*pt*(1-pt)^(n-1)
	pc=1-ps-pn
	fp=(S*ps)/(ps*ts+pc*tc+pn*tn)
	#plot(ECW, fp, type="line", col="red")
	i=which.max(fp)
	print(paste("OPTIMIZED VALUE FOR THE ECW: ", n, ECW[i]))
	OECW<-c(OECW, ECW[i])
}

N<-c(2:12)
r=seq(1.0, 3, 0.0001)
s=1
e=length(r)
m=floor(length(r)/2.0)
CWmin=1
i=1
epsilon = 0.01;

or = c()

for(n in N) {
     ECW = OECW[i]
     i = i + 1

	s=1
	e=length(r)
	m=floor(length(r)/2.0)

	pt=2/(ECW+1)
	pn=(1-pt)^n
	ps=n*pt*(1-pt)^(n-1)
	pc=1-ps-pn
	CWmin=2
	k=7

	
	diff = 1;
     while(diff > epsilon) {

		ra=r[s]
	     rb=r[e]
	     rm=r[m]

		#print(ra)
		#print(rb)
		#print(rm)

		a=(ECW+0.5)*2/CWmin*(1-pc^k)/(1-pc)
	
		fra=ra^k-a*ra-a*pc-pc^k
		frb=rb^k-a*rb-a*pc-pc^k
		frm=rm^k-a*rm-a*pc-pc^k

		fr=r^k-a*r-a*pc-pc^k

	     if(frm <= 0 & frb > 0) {
	      	s = m
	     } else if (frm > 0 & fra <= 0) {
			e = m
	     } else {
			break;
		}
		diff = abs(ra-rb);
		m=floor((s+e)/2.0)
	}

	print(paste("OPTIMIZED VALUE FOR THE BACKOFF FACTOR: ", n, ECW, ra))
	or = c(or, ra)
}


N<-c(2:12)
r=seq(1.0, 3, 0.001)
s=1
e=length(r)
m=floor(length(r)/2.0)
CWmin=1
i=1
epsilon = 0.01;

orp = c()

for(n in N) {
     ECW = OECW[i]
     i = i + 1

	s=1
	e=length(r)
	m=floor(length(r)/2.0)

	pt=2/(ECW+1)
	pn=(1-pt)^n
	ps=n*pt*(1-pt)^(n-1)
	pc=1-ps-pn
	CWmin=2
	k=7

	diff = 1;
     while(diff > epsilon) {

		ra=r[s]
	     rb=r[e]
	     rm=r[m]

		fr = (ECW + 1/(2*(2-pc)))*((2*(2-pc)*(1-pc^k))/(1-pc)) - CWmin*(pc^k*r^k-1)/(pc*r-1) + (r^(k-1)*CWmin-1)*(pc^k-1)
		fra = (ECW + 1/(2*(2-pc)))*((2*(2-pc)*(1-pc^k))/(1-pc)) - CWmin*(pc^k*ra^k-1)/(pc*ra-1) + (ra^(k-1)*CWmin-1)*(pc^k-1)
		frb = (ECW + 1/(2*(2-pc)))*((2*(2-pc)*(1-pc^k))/(1-pc)) - CWmin*(pc^k*rb^k-1)/(pc*rb-1) + (rb^(k-1)*CWmin-1)*(pc^k-1)
		frm = (ECW + 1/(2*(2-pc)))*((2*(2-pc)*(1-pc^k))/(1-pc)) - CWmin*(pc^k*rm^k-1)/(pc*rm-1) + (rm^(k-1)*CWmin-1)*(pc^k-1)

	     if(frm >= 0 & frb < 0) {
	      	s = m
	     } else if (frm < 0 & fra >= 0) {
			e = m
	     } else {
			break;
		}
		diff = abs(ra-rb);
		m=floor((s+e)/2.0)
	}
	#print(fr)
	#print(ra)
	#plot(r, fr)
	print(paste("OPTIMIZED VALUE FOR THE BACKOFF FACTOR: ", n, ECW, ra))
	orp = c(orp, ra)
}

pdf("or_rollback.pdf")
par(mfrow=c(2, 1))
plot(N, or, type="l", col="dark red", lwd=4, xlab="Number of stations, N", ylab="Backoff factor, r", main="Penalty backoff")
experimental<-c(1.4, 1.5, 1.6, 1.6, 1.7, 1.7, 1.8, 1.9, 1.9, 2.0, 2.0)
points(N, experimental, type="l", lty=2, lwd=3, col="black")
grid(col="black")
plot(N, orp, type="l", col="dark red", lwd=4, xlab="Number of stations, N", ylab="Backoff factor, r", main="Rollback backoff")
experimental<-c(1.2, 1.4, 1.5, 1.6, 1.6, 1.6, 1.7, 1.7, 1.8, 1.8, 1.8)
points(N, experimental, type="l", lty=2, lwd=3, col="black")
grid(col="black")
dev.off()

