/* The big table, one year at a time instead of one month at a time. A future is a row of 12 month pieces cut out of history, and there are only a few hundred different pieces.
   So for each piece it is worked out once what a year does to any amount: money at the end = money * G + K, as long as the money at the start is at least N. Spending that can be cut makes two such lines, all of it paid and none of it paid. In between, or below N, it is walked month by month, with the same rules as fast.c. Double numbers. */
#include <math.h>
#include <stdlib.h>
#define EACH for (long s = 0; s < S; s++)
static inline double lo(double a, double b) { return a < b ? a : b; }
static inline double hi(double a, double b) { return a > b ? a : b; }
typedef struct { long N, Y, S; const unsigned short *at; double money; const double *flow, *need, *want, *room; const unsigned char *due, *when; long marks; const long *mark; int slim; } Plan;      /* at: Y x N, which piece. mark: the year at whose end money should be there. want: spending that can be cut, room: how much of it fits. As in fast.c */
/* What the piece itself does, whatever the client is: back is S x 12, what one portfolio earns. c: 12 x S, growth since the start of the year. */
static void grow(long S, const float *back, double *c) {
  EACH { double g = 1; for (int m = 0; m < 12; m++) { g *= 1 + (double)back[s * 12 + m]; c[m * S + s] = g; } }
}
/* The falls and the growth of one portfolio in every future. No client in here. */
void falls(long N, long Y, long S, const unsigned short *at, const float *back, double *fall, double *grown, double *G) {
  double *c = malloc(12 * S * 8), *D = malloc(S * 8), *A = malloc(S * 8), *Z = malloc(S * 8), *q = malloc(N * 8); grow(S, back, c);
  EACH { double top = 1, d = 0, a = INFINITY; for (int m = 0; m < 12; m++) { const double g = c[m * S + s]; top = hi(top, g); d = hi(d, 1 - g / top); a = lo(a, g); } D[s] = d; A[s] = a; Z[s] = top; G[s] = c[11 * S + s]; }
  for (long f = 0; f < N; f++) { q[f] = 1; fall[f] = 0; grown[f] = 1; }      /* q: the old top, counted in the money of now */
  for (long y = 0; y < Y; y++) { const unsigned short *p = at + y * N; for (long f = 0; f < N; f++) { const long s = p[f]; fall[f] = hi(fall[f], hi(D[s], 1 - A[s] / q[f])); q[f] = hi(q[f], Z[s]) / G[s]; grown[f] *= G[s]; } }
  free(c); free(D); free(A); free(Z); free(q);
}
/* One way a year can go: the money line fl, good for a start between from and upto. */
typedef struct { double *K, *Q, *A, *B, *from, *upto, moved; } Way;
/* The money of one client with one portfolio. end: the money at the end. took: everything taken out so far. least: the smallest gap. paid: 1 = every bill is paid. mark: marks x N */
void years(const Plan *P, const float *back, double *W, double *took, double *least, unsigned char *paid, double *mark) {
  const long N = P->N, S = P->S; double *mem = malloc(S * 8 * (12 * 2 + 1 + 2 * (12 + 5))), *c = mem, *inv = c + 12 * S, *z = inv + 12 * S, *x_ = z + S; Way way[2];
  for (int k = 0; k < 2; k++) { way[k].B = x_; x_ += 12 * S; way[k].K = x_; x_ += S; way[k].Q = x_; x_ += S; way[k].A = x_; x_ += S; way[k].from = x_; x_ += S; way[k].upto = x_; x_ += S; }
  grow(S, back, c); for (long i = 0; i < 12 * S; i++) inv[i] = 1 / c[i]; const double *G = c + 11 * S;
  for (long f = 0; f < N; f++) { W[f] = P->money; took[f] = 0; least[f] = INFINITY; paid[f] = 1; }
  for (long y = 0; y < P->Y; y++) {
    const double *fl = P->flow + y * 12, *nd = P->need + y * 12, *wt = P->want + y * 12, *rm = P->room + y * 12; const unsigned char *due = P->due + y * 12, *when = P->when + y * 12; const unsigned short *at = P->at + y * N; int any = 0, soft = 0;
    for (int m = 0; m < 12; m++) { soft |= wt[m] > 0; any |= due[m] && !P->slim; }
    for (int k = 0; k <= soft; k++) {      /* 0: everything that can be cut is paid. 1: nothing of it is */
      Way *w = way + k; w->moved = 0; EACH { z[s] = 0; w->from[s] = 0; w->upto[s] = INFINITY; w->Q[s] = INFINITY; w->A[s] = INFINITY; }
      for (int m = 0; m < 12; m++) {
        const double x = k ? fl[m] : fl[m] - wt[m], low = !k && wt[m] > 0 ? hi(-rm[m], 0) : 0, top = -rm[m]; const double *ci = inv + m * S, *cm = c + m * S; double *bm = w->B + m * S; w->moved += hi(-x, 0);
        EACH { z[s] += x * ci[s]; w->from[s] = hi(w->from[s], low * ci[s] - z[s]); }
        if (k && wt[m] > 0) EACH w->upto[s] = lo(w->upto[s], top * ci[s] - z[s]);
        if (due[m] && !P->slim) { const double n = nd[m]; EACH { bm[s] = cm[s] * z[s] - n; w->Q[s] = lo(w->Q[s], bm[s]); w->A[s] = lo(w->A[s], cm[s]); } }
      }
      EACH { w->K[s] = z[s] * G[s]; w->from[s] += w->from[s] > 0 ? 1e-9 * w->from[s] + 1e-5 : 0; w->upto[s] -= 1e-9 * fabs(w->upto[s]) + 1e-5; }
    }
    for (long f = 0; f < N; f++) {
      const long s = at[f]; const double w = W[f]; const Way *a = w >= way[0].from[s] ? way : soft && w >= way[1].from[s] && w <= way[1].upto[s] ? way + 1 : 0;
      if (a) {
        if (any && w * a->A[s] + a->Q[s] < least[f]) { double l = least[f]; for (int m = 0; m < 12; m++) if (due[m]) l = lo(l, c[m * S + s] * w + a->B[m * S + s]); least[f] = l; }
        W[f] = w * G[s] + a->K[s]; took[f] += a->moved;
      } else {
        double v = w; const float *r = back + s * 12;
        for (int m = 0; m < 12; m++) { double x = (1 + (double)r[m]) * v + fl[m]; const double q = lo(hi(x + rm[m], 0), wt[m]); x -= q; v = hi(x, 0); took[f] += hi(q - fl[m], 0) + lo(x, 0); if (when[m]) paid[f] &= x >= -1e-6; if (due[m]) least[f] = lo(least[f], v - nd[m]); }
        W[f] = v;
      }
    }
    for (long k = 0; k < P->marks; k++) if (P->mark[k] == y) for (long f = 0; f < N; f++) mark[k * N + f] = W[f];
  }
  free(mem);
}
