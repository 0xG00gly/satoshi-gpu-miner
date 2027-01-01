#!/usr/bin/env python3
"""Recomputes the numbers in the README from the files in data/. Python 3, nothing to install.  Run: python3 code/verify.py
Stops with an error if the data is not what it should be. It checks the listed pairs. To check that none is missing, re-hash the ranges with scan.c"""
import csv, gzip, hashlib, math, os, struct, sys, datetime as dt
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', '')
RANGE, WAVE, STEPS = 163_840_000, 20_480_000, 10_000      # 1 range = 8 waves, 1 wave = 2,048 threads x 10,000 nonces
def read(f): return list(csv.DictReader(gzip.open(D + f, 'rt') if f.endswith('.gz') else open(D + f)))
pat = {int(r['height']): (bytes.fromhex(r['header_first_76_bytes_hex']), int(r['published_nonce'])) for r in read('patoshi_blocks.csv.gz')}
rows = read('pairs_398.csv')
pairs = [(int(r['height']), int(r['published_nonce']), int(r['other_valid_nonce'])) for r in rows]
blocks = read('all_blocks_0_55000.csv.gz')

def check(ok, what):
    if not ok: sys.exit('ERROR: ' + what)

def valid(height, nonce):        # nonces are written big-endian in Patoshi's headers
    h = hashlib.sha256(hashlib.sha256(pat[height][0] + struct.pack('>I', nonce)).digest()).digest()
    return int.from_bytes(h, 'little') <= 0xffff << 208

print('1. THE PAIRS')
print('   published nonces that are valid: %d of %d' % (sum(valid(h, n) for h, (_, n) in pat.items()), len(pat)))
print('   other nonces that are valid: %d of %d' % (sum(valid(h, x) for h, _, x in pairs), len(pairs)))
check(len(pat) == 19576 and len(pairs) == 398 and len(blocks) == 55001, 'missing rows')
check(len(set(pairs)) == len(pairs), 'duplicate pairs')
check(all(n != x for _, n, x in pairs), 'a pair with twice the same nonce')
check(all(valid(h, n) for h, (_, n) in pat.items()) and all(valid(h, x) for h, _, x in pairs), 'a nonce that is not valid')
print('   ranges used by Patoshi:', sorted({n // RANGE for _, n in pat.values()}))
check(all(pat[h][1] == n and n // RANGE == x // RANGE for h, n, x in pairs), 'a pair that does not match its block')

same = [(h, n, x) for h, n, x in pairs if n // WAVE == x // WAVE]
diff = [(h, n, x) for h, n, x in pairs if n // WAVE != x // WAVE]
print('\n2. ORDER OF THE WAVES')
above = sum((n // RANGE + 1) * RANGE - (n // WAVE + 1) * WAVE for _, n in pat.values()) / 2**32
below = sum(n // WAVE * WAVE - n // RANGE * RANGE for _, n in pat.values()) / 2**32
# If the waves were searched in a random order until the first hit, some of the higher ones would already have been searched with nothing in them
w = [math.exp(-WAVE / 2**32 * k) for k in range(8)]; left = sum(p * (7 - k) for k, p in enumerate(w)) / sum(w) / 7
print('   valid nonces in a higher wave: %d found, %.0f expected with the waves in a random order' % (sum(x // WAVE > n // WAVE for _, n, x in pairs), above * left))
print('   valid nonces in a lower wave:  %d found, %.0f expected' % (sum(x // WAVE < n // WAVE for _, n, x in pairs), below))

def higher(p, L=STEPS): return sum(n % L > x % L for _, n, x in p)
print('\n3. ORDER INSIDE A WAVE: is the published nonce the one with the higher last four digits?')
print('   same wave: %d of %d. Exceptions: %s' % (higher(same), len(same), [h for h, n, x in same if n % STEPS <= x % STEPS]))
print('   different waves (should be random): %d of %d' % (higher(diff), len(diff)))

print('\n4. LUCK')
role = {(int(r['height']), int(r['other_valid_nonce'])): r['role'] for r in rows}
find = [p for p in same if role[p[0], p[2]] == 'used to find the pattern']; test = [p for p in same if role[p[0], p[2]] == 'used to test it']
print('   used to find the pattern: %d of %d | used to test it: %d of %d' % (higher(find), len(find), higher(test), len(test)))
print('   test pairs vs a coin toss: 1 in %.0f' % (2**len(test) / sum(math.comb(len(test), k) for k in range(higher(test), len(test) + 1))))
# Strict version. Only the test pairs where the other nonce is below. Each published nonce is kept as it is, and the other one
# could be anywhere below it in the wave. A published nonce ending in 9,000 passes easily, one ending in 1,000 does not.
low = [(h, n, x) for h, n, x in test if x < n]; dist = [1.0]
for h, n, x in low:
    room = n % WAVE; q, m = divmod(room, STEPS); p = (q * (n % STEPS) + min(m, n % STEPS)) / room
    dist = [(dist[k] * (1 - p) if k < len(dist) else 0) + (dist[k - 1] * p if k else 0) for k in range(len(dist) + 1)]
print('   strict version: %d of %d, 1 in %.0f' % (higher(low), len(low), 1 / sum(dist[higher(low):])))

print('\n5. OTHER WAYS TO SPLIT A WAVE, pairs that work out of %d' % len(same))
def split(parts):                # equal blocks, each searched from the top down
    L = WAVE / parts; pos = lambda v: (WAVE - 1 - v % WAVE) % L
    return sum(pos(n) < pos(x) for _, n, x in same)
for parts, name in ((1, 'one straight countdown'), (4, '4 processors'), (5, '5 processors'), (6, '6 processors (full PS3)'), (16, '4 processors x 4 lanes'), (20, '5 processors x 4 lanes'), (24, '6 processors x 4 lanes'), (2048, '2,048 threads x 10,000')):
    print('   %-26s %d' % (name, split(parts)))
best = sorted(((higher(same, L), L) for L in range(2, 300_001) if L != STEPS), reverse=True)[0]
print('   best of all other lengths from 2 to 300,000: %d (length %s)' % best)

print('\n6. NUMBER OF PROCESSORS, 256 threads on each, over all %d pairs' % len(pairs))
def bad(procs, threads=256):     # pairs where the nonce that should have been published is not
    c = 0
    for _, n, x in pairs:
        n, x = n % RANGE, x % RANGE; w, v = n // (STEPS * threads * procs), x // (STEPS * threads * procs)
        c += w < v or (w == v and n % STEPS < x % STEPS)
    return c
print('   processors: pairs that do not work |', ', '.join('%d: %d' % (p, bad(p)) for p in (1, 2, 3, 4, 6, 7, 8, 10, 12, 14, 16, 24)))
print('   same order as 8 x 256: 16 x 128 gives %d, 4 x 512 gives %d, 32 x 64 gives %d' % (bad(16, 128), bad(4, 512), bad(32, 64)))

print('\n7. SPEED PER RANGE, from the extraNonce and the timestamps')
# Two Patoshi blocks in a row, extraNonce up by 1 to 100. He leaves c.5 minutes between blocks, so the gap should be at least
# 299 s + (steps x seconds per step). Takes the seconds per step for which the gaps start the most sharply at that point.
B = [(r['patoshi'] == '1', int(r['time_unix']), int(r['extranonce'])) for r in blocks]
for name, lo, hi in (('five ranges', 1, 18004), ('four ranges', 18005, 21308), ('two or three', 21309, 32255)):
    Q = [(B[h][2] - B[h - 1][2], B[h][1] - B[h - 1][1]) for h in range(lo + 1, hi + 1) if B[h][0] and B[h - 1][0] and 1 <= B[h][2] - B[h - 1][2] <= 100]
    _, k = max((sum((299 <= b - k / 10 * a < 340) - (259 <= b - k / 10 * a < 299) for a, b in Q), k / 10) for k in range(301))
    print('   %-13s %.1f s per step, %.1f MH/s' % (name, k, RANGE / k / 1e6))
ops = 125 * (6 * 3 + 4 + 7 + 3 + 4) + 93 * (4 * 3 + 2 + 4 + 3) + 8       # 32-bit operations per hash, no rotate instruction
print('   operations per hash: %d' % ops)
for name, shaders, mhz in (('9600 GT', 64, 1625), ('8800 GT / 9800 GT', 112, 1500), ('9800 GTX', 128, 1688)):
    v = shaders * mhz / ops; print('   %-18s %.1f MH/s at most, so 14.5 is %.0f%% of it' % (name, v, 1450 / v))

print('\n8. THE NETWORK')
T = [(int(r['time_unix']), int(r['bits_hex'], 16), r['patoshi'] == '1') for r in blocks[1:]]
work = lambda b: (0xffff << 208) / ((b & 0xffffff) << 8 * ((b >> 24) - 3)) * 2**32
ts = lambda *a: int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()); utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc); day = lambda t: '%d %s' % (utc(t).day, utc(t).strftime('%b %Y'))
def mhs(a, b, who): return sum(work(x) for t, x, p in T if a <= t < b and p == who) / (b - a) / 1e6
a, b = ts(2009, 12, 12), ts(2009, 12, 13); print('   12 Dec 2009: %d of %d blocks' % (sum(p for t, _, p in T if a <= t < b), sum(a <= t < b for t, _, _ in T)))
a, b = ts(2009, 12, 1), ts(2010, 1, 1); print('   December 2009: %d of %d blocks, %.1f MH/s on average' % (sum(p for t, _, p in T if a <= t < b), sum(a <= t < b for t, _, _ in T), mhs(a, b, True)))
F = 5 * 86400; top = max((mhs(t, t + F, False), t) for t in range(ts(2009, 1, 9), ts(2009, 12, 28), 86400))
print('   everyone else, best five days of 2009: %.1f MH/s (from %s). Five cards non-stop = 72.5, so %.1fx' % (top[0], day(top[1]), 72.5 / top[0]))
print('   everyone else in 2010, five days from:', ', '.join('%s %.0f' % (day(t)[:-5], mhs(t, t + F, False)) for t in (ts(2010, 2, 1), ts(2010, 3, 1), ts(2010, 4, 1), ts(2010, 4, 8), ts(2010, 4, 13), ts(2010, 4, 18), ts(2010, 4, 28))))
