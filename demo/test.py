import numpy as np
from mie_crypto import encrypt, decrypt

K1 = "5295BA0009046C9825358AE378554C4258C223090F5D14F06E2993D9145A0C59"
img = np.random.randint(0, 65536, size=(64, 64), dtype=np.int64)

for mode in ["BX", "MA"]:
    c = encrypt(img, K1, bit_depth=16, mode=mode)
    d = decrypt(c, K1, bit_depth=16, mode=mode)
    print(f"MIE-{mode} -> ¿Descifrado exacto?: {np.array_equal(img, d)}")