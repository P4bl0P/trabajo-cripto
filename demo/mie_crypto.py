import numpy as np


def is_valid_key(key_hex):
    cleaned = key_hex.strip()
    if len(cleaned) != 64:
        return False
    try:
        int(cleaned, 16)
        return True
    except ValueError:
        return False


def parse_key(key_hex):
    cleaned = key_hex.strip()
    if not is_valid_key(cleaned):
        raise ValueError("La clave debe tener exactamente 64 caracteres hexadecimales.")

    bits = bin(int(cleaned, 16))[2:].zfill(256)
    scale = float(1 << 52)

    x0 = int(bits[0:52], 2) / scale
    r = int(bits[52:104], 2) / scale
    d1 = int(bits[104:128], 2)
    d2 = int(bits[128:152], 2)
    r1 = int(bits[152:204], 2) / scale
    r2 = int(bits[204:256], 2) / scale

    states = []
    for d_i, r_i in ((d1, r1), (d2, r2)):
        init_x = (d_i * (x0 + r_i)) % 1.0
        init_r = (d_i * (r + r_i)) % 4.0
        if init_x == 0.0:
            init_x = 1e-10
        states.append((init_x, init_r))
    return states


def lss_sequence(x0, r, length, transient=200):
    x = float(x0)
    for _ in range(transient):
        x = (r * x * (1.0 - x) + ((4.0 - r) * np.sin(np.pi * x)) / 4.0) % 1.0

    seq = np.empty(length, dtype=np.float64)
    for i in range(length):
        x = (r * x * (1.0 - x) + ((4.0 - r) * np.sin(np.pi * x)) / 4.0) % 1.0
        seq[i] = x
    return seq


def build_s_matrix(seq_a, seq_b):
    rows = len(seq_a)
    cols = len(seq_b)
    perm_i = np.argsort(seq_a)
    perm_j = np.argsort(seq_b)

    s_mat = np.empty((rows, cols), dtype=np.int64)
    for i in range(rows):
        s_mat[i] = np.roll(perm_j, -int(perm_i[i]))
    return s_mat


def scramble(mat, s_mat):
    rows, cols = mat.shape
    out = np.empty_like(mat)
    row_idx = np.arange(rows)

    for j in range(cols):
        col_idx = s_mat[:, j]
        shift = int(s_mat[0, j]) + 1
        out[row_idx, col_idx] = np.roll(mat[row_idx, col_idx], -shift)
    return out


def unscramble(mat, s_mat):
    rows, cols = mat.shape
    out = np.empty_like(mat)
    row_idx = np.arange(rows)

    for j in range(cols):
        col_idx = s_mat[:, j]
        shift = int(s_mat[0, j]) + 1
        out[row_idx, col_idx] = np.roll(mat[row_idx, col_idx], shift)
    return out


def diffuse(mat, q_mat, bits, mode="MA"):
    mod_val = 1 << bits
    t_flat = mat.ravel(order="F")
    q_flat = q_mat.ravel(order="F")
    total = t_flat.size
    c_flat = np.empty(total, dtype=np.int64)

    if mode == "BX":
        c_flat[0] = t_flat[0] ^ t_flat[-1] ^ q_flat[0]
        for k in range(1, total):
            c_flat[k] = t_flat[k] ^ c_flat[k - 1] ^ q_flat[k]
    elif mode == "MA":
        c_flat[0] = (t_flat[0] + t_flat[-1] + q_flat[0]) % mod_val
        for k in range(1, total):
            c_flat[k] = (t_flat[k] + c_flat[k - 1] + q_flat[k]) % mod_val
    else:
        raise ValueError("Variante no soportada. Usa 'MA' o 'BX'.")

    return c_flat.reshape(mat.shape, order="F")


def undiffuse(mat, q_mat, bits, mode="MA"):
    mod_val = 1 << bits
    c_flat = mat.ravel(order="F")
    q_flat = q_mat.ravel(order="F")
    t_flat = np.empty_like(c_flat)

    if mode == "BX":
        t_flat[1:] = c_flat[1:] ^ c_flat[:-1] ^ q_flat[1:]
        t_flat[0] = c_flat[0] ^ t_flat[-1] ^ q_flat[0]
    elif mode == "MA":
        t_flat[1:] = (c_flat[1:] - c_flat[:-1] - q_flat[1:]) % mod_val
        t_flat[0] = (c_flat[0] - t_flat[-1] - q_flat[0]) % mod_val
    else:
        raise ValueError("Variante no soportada. Usa 'MA' o 'BX'.")

    return t_flat.reshape(mat.shape, order="F")


def round_matrices(rows, cols, bits, init_x, init_r):
    mod_val = 1 << bits
    seq = lss_sequence(init_x, init_r, rows + cols + rows * cols)
    s_mat = build_s_matrix(seq[:rows], seq[rows:rows + cols])
    q_raw = np.floor(seq[rows + cols:] * mod_val).astype(np.int64) % mod_val
    q_mat = q_raw.reshape((rows, cols), order="F")
    return s_mat, q_mat


def encrypt(img, key_hex, bits=8, mode="MA"):
    plain = np.asarray(img, dtype=np.int64)
    h, w = plain.shape
    mod_val = 1 << bits

    state = np.random.randint(0, mod_val, size=(h + 2, w + 2), dtype=np.int64)
    state[1:-1, 1:-1] = plain

    rows, cols = state.shape
    for init_x, init_r in parse_key(key_hex):
        s_mat, q_mat = round_matrices(rows, cols, bits, init_x, init_r)
        state = scramble(state, s_mat)
        state = diffuse(state, q_mat, bits, mode)

    return state


def decrypt(cipher, key_hex, bits=8, mode="MA"):
    state = np.asarray(cipher, dtype=np.int64)
    rows, cols = state.shape
    states = parse_key(key_hex)

    rounds = []
    for init_x, init_r in states:
        rounds.append(round_matrices(rows, cols, bits, init_x, init_r))

    for s_mat, q_mat in reversed(rounds):
        state = undiffuse(state, q_mat, bits, mode)
        state = unscramble(state, s_mat)

    return state[1:-1, 1:-1]
