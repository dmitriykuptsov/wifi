# Case 1 with frozen counters

[Four-page report](results/case1/case1.pdf) · [Predictions and trials](results/case1/peaks.csv) · [Solver](frozen_model.py) · [Reproduction commands](README.md)

The recommendation for [Section 6](../backoff-measure.pdf) is to retain the revised Equation (3) as an eligible-slot rate, change how the state weights and the channel-slot probabilities are obtained, and maximize Equation (7) directly over the backoff factor $r$. This is a proposed model for the simulator's rules.

## What we can count exactly

Assume $N$ symmetric saturated stations, uniform independent counter draws within a state, collision-only losses and the retry transitions in [backoff.py](backoff.py). A waiting station decrements its counter once per idle slot and keeps its residual counter through any busy slots. A zero draw allows an immediate attempt in the next slot. We assume stationary long-run averages. Slot probabilities count events, so a long transmission still counts as one busy slot.

Let $I,S,C$ count idle slots, successful slots and collisions. Let $A$ count individual attempts, including each transmitter involved in a collision. For each station an initial draw of $B$ consumes exactly $B$ idle ticks plus one attempt slot. The incomplete countdowns at the observation boundaries contribute bounded errors. Thus the mean initial draw per attempt satisfies $b=\lim NI/A$. Equation (3) with the corrected numerator follows for eligible slots.

$$
p_{\rm eligible}=\lim\frac{A}{NI+A}=\frac{1}{b+1}.
$$

Group one idle tick with any following busy slots up to the next idle tick. There can be zero, one or several busy slots in an interval. Write $s=\lim S/I$, $c=\lim C/I$ and $D=1+s+c$. The global-slot identities replacing Equations (4)–(6) are

$$
p_n=\frac1D,\qquad p_s=\frac{s}{D},\qquad p_c=\frac{c}{D}.
$$

The attempt rate in all channel slots, the failure probability given an attempt, and the mean number of frozen slots per attempt are

$$
p_{\rm global}=\lim\frac{A}{N(I+S+C)}=\frac{p_n}{b},\qquad
q=\lim\frac{A-S}{A}=1-\frac{sb}{N},\qquad
E[F]=b(s+c)-1.
$$

Thus $p_{\rm global}=1/(b+1+E[F])$. The channel-slot probabilities still require counts of successes and collisions. Substituting the marginal global rate into a binomial expression assumes independence in each global slot, which the freezing rule does not guarantee.

For example, at $N=12$ and rollback $r=1.35859$, the model gives $b=46.714$ and $E[F]=9.711$. This gives 2.096% attempts per eligible slot and 1.741% per global slot. A collision occupies about 2.09% of global slots, while about 20.75% of attempts fail. These probabilities have different denominators.

## How to predict the counts from N and r

### State weights for Equations (1) and (2)

Use a state $i$ for each retry index, including a separate copy for penalized packets. Its width $W_i$ counts the possible integer draws, its probability of drawing zero is $z_i=1/W_i$, and its successor on success or failure is $g(i)$ or $f(i)$. The last failure drops the packet and uses the appropriate new-packet state. The simulator and solver round $16r^{\rm stage}$ to the nearest integer with halves rounded up.

Let $x_i$ be the fraction of all attempts made in state $i$. The expected backoff term in the paper remains $(W_i-1)/2$. The first-attempt probabilities below refer to the first busy slot immediately following an idle tick, which can include retry attempts.

$$
b=\sum_i x_i\frac{W_i-1}{2},\qquad
a_i=\frac{x_i(1-z_i)}{b}.
$$

Each station makes $1/b$ attempts per idle tick. The fraction $1-z_i$ of state-$i$ draws are positive and therefore end with an idle tick. The remaining draws continue a run of busy slots. This proves the marginal start probabilities $a_i$.

For rollback the attempted states follow decreasing stages 6 through 0. If every attempted state had the same conditional failure probability $q$, its attempt weights would be proportional to $1,q,\ldots,q^6$ in retry order. Here the solver updates the weights using the success and failure flow from each state. It never uses the fraction of collision slots as a retry probability. For penalty it tracks the normal and penalized retry states separately.

### Independence assumption and immediate retries

**Approximation for adaptive widths.** Immediately after an idle tick, approximate the stations' starting actions as independent, with probabilities $a_i$ of sending in state $i$ and $1-\sum_i a_i$ of waiting. Stations can have correlated retry histories, so agreement with simulation must be checked. Subsequent transmissions in the same interval follow the protocol, including all zero redraws.

Number the possible busy slots in an interval by $j=0,1,\ldots$. Use two per-station vectors.

- $u_{j,i}$ is the probability of an actual transmission in state $i$ in busy slot $j$.
- $v_{j,i}$ is the probability of reaching that slot on a hypothetical path of failures and immediate zero redraws. This path continues through a hypothetical failure even if the station would have succeeded alone.

Start with $u_0=v_0=a$. Let $V_j=\sum_i v_{j,i}$. A collision at depth $j$ occurs exactly when at least two hypothetical paths reach it. Those two stations must already have collided at every earlier depth in this interval. Once a lone station wins, no other station can join it until an idle tick occurs. This allows a binomial calculation for the **paths** at each depth.

$$
d_{j,i}=v_{j,i}\big[1-(1-V_j)^{N-1}\big],\qquad
h_{j,i}=u_{j,i}-d_{j,i}.
$$

Here $d$ counts failed attempts and $h$ counts successful attempts per station per interval. The expected number of collision slots at this depth is

$$
c_j=1-(1-V_j)^N-NV_j(1-V_j)^{N-1}.
$$

After the attempt, the probability mass drawing a new counter in state $t$ is

$$
y_{j,t}=\sum_{i:g(i)=t}h_{j,i}+\sum_{i:f(i)=t}d_{j,i}.
$$

Only zero draws continue immediately.

$$
u_{j+1,t}=z_t y_{j,t},\qquad
v_{j+1,t}=z_t\sum_{i:f(i)=t}v_{j,i}.
$$

Let $Y_t=\sum_j y_{j,t}$. Every draw eventually produces an attempt, so the stationary update is $x'_t=Y_t/\sum_kY_k$. At the solution,

$$
s=N\sum_{j,i}h_{j,i},\qquad c=\sum_j c_j,\qquad \sum_tY_t=1/b.
$$

The solver starts in the new-packet state. It averages the old and updated weights at each iteration and stops when their undamped absolute differences sum to less than $10^{-12}$. It ends a busy sequence below $10^{-16}$ active mass and checks countdown balance. These are numerical convergence tests. They do not prove uniqueness for other parameter ranges.

### Exact fixed-width check

If every draw uses a common width $W$, a station's successive positive draws are independent uniform spacings from 1 to $W-1$ on the idle clock. Each station therefore starts an interval with an attempt at rate $2/W$, independently of the other stations. It continues at every subsequent depth with probability $1/W$, regardless of its previous outcome. The probability of transmitting at depth $j$ is $v_j=2/W^{j+1}$. Thus

$$
s=\sum_{j\ge0}Nv_j(1-v_j)^{N-1},\qquad
c=\sum_{j\ge0}\big[1-(1-v_j)^N-Nv_j(1-v_j)^{N-1}\big].
$$

This result is exact for independent draws with a constant width. The tests compare the solver with this formula and with enumeration of zero-redraw branches in small systems.

## Equation (7) and validation

Dividing expected delivered bits and duration per interval by the same $D$ gives the channel-slot formulation of Equation (7). With Table 2 timings and a 1,540-byte frame,

$$
F(r)=\frac{8(1540)s(r)}{9+322s(r)+292c(r)}\quad\text{Mb/s}.
$$

Each idle tick appears once. Adding another average backoff delay to the busy durations would double-count the countdown in this timing convention.

[run_frozen.py](run_frozen.py) evaluates 161 factors from 1.00 through 2.60 at spacing 0.01 for each $N=2,\ldots,12$ and both protocols. It selects the largest predicted throughput on the grid before reading simulation or paper outcomes. It also checks every fixed integer width from 2 to 160. Ten new seeds per selected setting generate 150,000 busy slots apiece after 4,000 warm-up events.

The [comparison at the earlier factors](results/case1/at_revised.csv) holds $r$ fixed at the previous independent model's optimum with the revised Equation (3). Across 22 settings the mean absolute throughput error falls from 0.5680 to 0.0090 Mb/s. At the new model's selected factors, the [fresh countdown trials](results/case1/replicates.csv) give a mean absolute throughput error of 0.0099 Mb/s. Across all 2,222 shared points of the [refined simulation grid](results/refined/sweep.csv) the error is 0.0137 Mb/s.

These checks support the approximation for the stated simulation. Neighboring factors can give nearly equal throughput. The results do not establish the exact continuous optimum or explain the higher experimental factors in Figures 20–21. A testbed comparison would also need the traffic process, actual slot durations, retry traces and failures unrelated to simultaneous transmissions.
