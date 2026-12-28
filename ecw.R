library("plotly")
CWmin<-16
k<-6
p<-c(0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.9, 0.95)
r<-c(1.3, 1.35, 1.4, 1.45, 1.5, 1.55, 1.6, 1.65, 1.7, 1.75, 1.8, 1.85, 1.9, 1.95, 2.0)
res<-list()
for (i in 1:15) {
	#ECW<-CWmin/2*(1-p)/(1-p^k)*(p^k-r[i]^k)/(p-r[i])-1/2
        ECW<-(1-p)/(2*(2-p)*(1-p^k))*(CWmin*(p^k*r^k-1)/(p*r-1)-(r^(k-1)*CWmin-1)*(p^k-1))-1/(2*(2-p))
	res[i]<-list(ECW)
}
print(res)
fig<-plot_ly(type="surface", 
  x = ~p,
  y = ~r,
  z = ~res)
fig <- fig %>% layout(
    scene = list(
      xaxis = list(nticks = 16),
      zaxis = list(nticks = 15),
      camera = list(eye = list(x = 0, y = -1, z = 0.5)),
      aspectratio = list(x = .9, y = .8, z = 0.2)))

fig
