"""NumPy version of the anchored hybrid. Loads live/model.npz; TensorFlow is not needed."""
import numpy as np
from pathlib import Path
sig = lambda x: 1/(1+np.exp(-x))

def lstm(x, W, U, b, back=False):
    n = b.size//4; h = np.zeros((len(x), n)); c = h.copy(); out = []; T = range(x.shape[1])
    for t in (reversed(T) if back else T):
        z = x[:, t] @ W + h @ U + b; i, f, g, o = (z[:, k*n:(k+1)*n] for k in range(4)); c = sig(f)*c + sig(i)*np.tanh(g); h = sig(o)*np.tanh(c); out.append(h)
    return np.stack(out[::-1] if back else out, 1)
def norm(x, g, b): m = x.mean(-1, keepdims=True); return (x-m)/np.sqrt(((x-m)**2).mean(-1, keepdims=True)+1e-3)*g + b

def network(x, w):
    h = norm(np.concatenate([lstm(x, *w[0:3]), lstm(x, *w[3:6], back=True)], -1), w[6], w[7])
    q, k, v = (np.einsum('btd,dhk->bthk', h, w[i]) + w[i+1] for i in (8, 10, 12))
    a = np.einsum('bthk,bshk->bhts', q, k)/np.sqrt(q.shape[-1]); a = np.exp(a-a.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True)
    z = norm(h + np.einsum('bthk,hkd->btd', np.einsum('bhts,bshk->bthk', a, v), w[14]) + w[15], w[16], w[17]).mean(1)
    u = z @ w[18] + w[19]; u = (u*sig(u)).reshape(len(x), 5, 32); return u @ w[20] + w[21]

class Anchored:
    def __init__(self, path=Path(__file__).with_name('model.npz')):
        z = np.load(path); self.z = z; self.cols = [str(c) for c in z['cols']]; self.w = [[z[f'w{k}_{i}'] for i in range(22)] for k in range(int(z['seeds']))]
        self.trained_to, self.data_to = str(z['trained_to']), str(z['data_to'])
    def self_test(self): return float(np.abs(network(self.z['check_x'].astype(float), self.w[0]) - self.z['check_y']).max())
    def forecast(self, window, last_price, ew):
        """window: last 60 rows of the raw feature columns; returns centre, low and high for the midpoint of the next 1..5 trading days."""
        x = np.clip((np.asarray(window, float)-self.z['mean'])/self.z['std'], -8, 8)[None]; o = np.concatenate([network(x, w) for w in self.w])
        cm = np.cumsum(o[..., 0], 1); s = np.sqrt(np.cumsum(np.exp(np.clip(o[..., 1], -8, 4)), 1).mean(0)+cm.var(0)); m = cm.mean(0)
        f = lambda k: last_price*np.exp(ew*(m + k*self.z['q80']*s)); return f(0), f(-1), f(1)
