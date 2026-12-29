"""Scale2x(EPX): 화소 색을 새로 만들지 않고 계단만 매끈하게 두 배로 키운다(시장 얼굴·상체 도구가 쓴다. 건물·배경·작은 그림은 pixup.py)."""
import numpy as np
def scale2x(a):
    h, w = a.shape[:2]; P = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode='edge').astype(np.int32)
    key = (P[..., 0] << 24) | (P[..., 1] << 16) | (P[..., 2] << 8) | P[..., 3]
    E = key[1:-1, 1:-1]; B = key[:-2, 1:-1]; H = key[2:, 1:-1]; D = key[1:-1, :-2]; F = key[1:-1, 2:]
    cE = a; cB = P[:-2, 1:-1]; cH = P[2:, 1:-1]; cD = P[1:-1, :-2]; cF = P[1:-1, 2:]
    ok = (B != H) & (D != F)
    e0 = np.where((ok & (D == B))[..., None], cD, cE); e1 = np.where((ok & (B == F))[..., None], cF, cE)
    e2 = np.where((ok & (D == H))[..., None], cD, cE); e3 = np.where((ok & (H == F))[..., None], cF, cE)
    out = np.zeros((h * 2, w * 2, 4), np.uint8); out[0::2, 0::2] = e0; out[0::2, 1::2] = e1; out[1::2, 0::2] = e2; out[1::2, 1::2] = e3
    return out
