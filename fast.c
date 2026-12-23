/* The month by month sums of engine.py (_walk and _row), for one portfolio. Same formulas, same order, double numbers.
   Works on BL futures at a time, month after month, so the chip can do several futures at once. */
#include <math.h>
#include <string.h>
#include <stdlib.h>
#define BL 256
/* Adds the way numpy does, so the last digit is the same too. */
static double sum(const double *a, long n) {
  if (n < 8) { double s = 0; for (long i = 0; i < n; i++) s += a[i]; return s; }
  if (n <= 128) {
    double r[8]; long i; for (int k = 0; k < 8; k++) r[k] = a[k];
    for (i = 8; i < n - n % 8; i += 8) for (int k = 0; k < 8; k++) r[k] += a[i + k];
    double s = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7])); for (; i < n; i++) s += a[i]; return s;
  }
  long h = n / 2; h -= h % 8; return sum(a, h) + sum(a + h, n - h);
}
#define EACH for (int p = 0; p < n; p++)
static inline double lo(double a, double b) { return a < b ? a : b; }
static inline double hi(double a, double b) { return a > b ? a : b; }

typedef struct {
  long N, T;                      /* futures, months */
  const float *R;                 /* N x T x 6 */
  double money, w3;               /* start, share of cash */
  const double *flow, *first, *want, *keep, *wish;      /* first, want: may be missing */
  /* only for the table */
  const double *still;            /* N x T: all cash in the same futures */
  const double *need, *big; const unsigned char *due;   /* the need line, what the gap is counted in, the months that count */
  double soft;
  long items; const unsigned char *when; const double *later;     /* items x T */
  long marks; const long *mark;
  int other, use; double elsewhere;
  int slim;                       /* only what the safety check needs */
} Plan;
typedef struct { double *end, *fall, *grown, *year, *last, *worst, *cost, *least, *total, *full, *mark, *A, *Ay, *had, *all, *kept, *rest; unsigned char *paid, *alone; } Out;

/* r: N x T, what the portfolio earns each month (from numpy). g, v, raw, out: T x N or missing. o: missing = only the walk. Futures a to b. */
void run(const Plan *P, const float *r, long a, long b, double *g_, double *v_, double *raw_, double *out_, Out *o) {
  const long T = P->T, Y = T / 12; double *had = o && P->other && !P->slim ? malloc(2 * BL * T * sizeof(double)) : 0, *all = had ? had + BL * T : 0;      /* future by future, month after month */
  const int steps = P->first || P->want; const double inv = 1 - P->w3; const int needs_cash = P->first || (o && P->other);
  static _Thread_local float back[BL], cashf[BL];
  for (long s = a; s < b; s += BL) {
    const int n = (int)lo(BL, b - s); const float *rr = r + s * T, *cc = P->R + s * T * 6 + 3;
    double G[BL], S[BL], M[BL], L[BL], V[BL], Vp[BL], raw[BL], out[BL], top[BL], dd[BL], tk[BL], wm[BL], ratio[BL], cost[BL], least[BL], full[BL], Gy[BL], Gp[BL], A[BL], Ay[BL], O[BL], Op[BL], Q[BL], tk2[BL], up[BL], x[BL], worth[BL]; unsigned char alone[BL];
    EACH { G[p] = 1; S[p] = 0; M[p] = -INFINITY; L[p] = 0; V[p] = P->money; top[p] = 1; dd[p] = 0; tk[p] = 0; wm[p] = INFINITY; cost[p] = 0; least[p] = INFINITY; full[p] = 0; Gy[p] = 1; A[p] = 1; Ay[p] = 1; O[p] = P->elsewhere; Q[p] = 1; tk2[p] = 0; alone[p] = 1; }
    if (o) for (long k = 0; k < P->items; k++) memset(o->paid + k * P->N + s, 1, n);
    for (long t = 0; t < T; t++) {
      const double fl = P->flow[t];
      EACH back[p] = rr[p * T + t];
      if (needs_cash) EACH cashf[p] = cc[(p * T + t) * 6];
      memcpy(Vp, V, n * sizeof(double)); if (o && P->other) memcpy(Gp, G, n * sizeof(double));
      if (P->first) {
        const double f = P->first[t];
        EACH { double c = cashf[p], v = V[p], m = ((double)back[p] - c) / inv, z = lo(v - f, inv * v); z = hi(z, 0); z /= hi(v, 1e-9); z *= m; z += 1 + c; G[p] *= z; x[p] = z * v + fl; }
        if (P->want) { const double q = P->want[t], k = P->keep[t], h = P->wish[t]; EACH { double y = lo(hi(x[p] + h - k, 0), q); x[p] -= y; out[p] = fl - y; } }
        EACH { raw[p] = x[p]; V[p] = hi(x[p], 0); }
      } else if (steps) {
        const double q = P->want[t], room = P->wish[t] - P->keep[t];
        EACH { double u = 1 + (double)back[p]; G[p] *= u; double y = u * V[p] + fl, z = lo(hi(y + room, 0), q); raw[p] = y - z; out[p] = fl - z; V[p] = hi(raw[p], 0); }
      } else {
        const double mo = P->money;
        EACH { double u = 1 + (double)back[p]; G[p] *= u; S[p] += fl / G[p]; double Z = mo + S[p], old = L[p]; M[p] = hi(M[p], -Z); L[p] = hi(M[p], 0); V[p] = G[p] * (Z + L[p]); raw[p] = G[p] * (Z + old); }
      }
      if (!P->want) EACH out[p] = fl;
      if (g_) { memcpy(g_ + t * P->N + s, G, n * sizeof(double)); memcpy(v_ + t * P->N + s, V, n * sizeof(double)); memcpy(raw_ + t * P->N + s, raw, n * sizeof(double)); if (out_) memcpy(out_ + t * P->N + s, out, n * sizeof(double)); }
      if (!o) continue;
      EACH { top[p] = hi(top[p], G[p]); dd[p] = hi(dd[p], 1 - G[p] / top[p]); }
      if (!P->slim) {
        if (P->first && inv > .001) { const double f = P->first[t]; EACH full[p] += lo(hi((1 - f / hi(Vp[p], 1e-9)) / inv, 0), 1); }
        const double *st = P->still + s * T;
        EACH { tk[p] += hi(-out[p], 0) + lo(raw[p], 0); worth[p] = hi(V[p] + tk[p], 1); ratio[p] = worth[p] / st[p * T + t]; wm[p] = lo(wm[p], ratio[p]); }
        if (P->due[t]) { const double q = P->need[t], z = P->big[t]; EACH { double y = V[p] - q; least[p] = lo(least[p], y); x[p] = lo(hi(y / z, -1), 9) / -P->soft; } EACH cost[p] += exp(x[p]); }
      }
      if (P->other) {
        if (P->when[t]) { const double l = P->later[t]; EACH alone[p] &= raw[p] + l >= -1e-6; }
        memcpy(Op, O, n * sizeof(double));
        if (P->use) EACH { double y = O[p] * (1 + (double)cashf[p]), z = lo(hi(-raw[p], 0), y); raw[p] += z; O[p] = y - z; }
        else EACH { Q[p] *= 1 + (double)cashf[p]; O[p] = P->elsewhere * Q[p]; }
        if (!P->slim) {
          EACH { double h = Vp[p], q = Op[p], c = 1.0f + cashf[p], z = h + q; up[p] = z > 1 ? (h * G[p] / Gp[p] + q * c) / hi(z, 1) : c; A[p] *= up[p]; had[p * T + t] = h; all[p * T + t] = z; tk2[p] += hi(-out[p], 0) + lo(raw[p], 0); }
        }
      }
      for (long k = 0; k < P->items; k++) if (P->when[k * T + t]) { const double l = P->later[k * T + t]; unsigned char *ok = o->paid + k * P->N + s; EACH ok[p] &= raw[p] + l >= -1e-6; }
      for (long k = 0; k < P->marks; k++) if (P->mark[k] == t) memcpy(o->mark + k * P->N + s, V, n * sizeof(double));
      if (!P->slim && t % 12 == 11) {
        const long y = t / 12; EACH { o->year[(s + p) * Y + y] = G[p] / Gy[p] - 1; Gy[p] = G[p]; }
        if (P->other) EACH { o->Ay[(s + p) * Y + y] = A[p] / Ay[p] - 1; Ay[p] = A[p]; }
      }
    }
    if (!o) continue;
    EACH { const long i = s + p; o->end[i] = hi(V[p], 1); o->fall[i] = dd[p]; }
    if (P->slim) continue;
    EACH { const long i = s + p; o->grown[i] = G[p]; o->last[i] = ratio[p]; o->worst[i] = wm[p]; o->cost[i] = cost[p]; o->least[i] = least[p]; o->total[i] = worth[p]; o->full[i] = full[p] / T; }
    if (P->other) EACH { const long i = s + p; o->A[i] = A[p]; if (steps) { double q = 0; for (long t = 0; t < T; t++) q += had[p * T + t]; o->had[i] = q; } else o->had[i] = sum(had + p * T, T); o->all[i] = sum(all + p * T, T); o->rest[i] = V[p] + O[p]; o->kept[i] = o->rest[i] + tk2[p]; o->alone[i] = alone[p]; }
  }
  free(had);
}
