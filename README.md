# Satoshi was a GPU miner, most likely using five 9600 GTs

This is the data and the code behind my note on what Patoshi was mining with.

Short version: when a Patoshi block has two valid nonces in the same range, the one he published tells you how he was searching. It looks like 2,048 threads doing 10,000 nonces each, which is how you would use a GPU, and the speed points to a 9600 GT for each of his five ranges.

It started from [Conor Grogan's post](https://x.com/jconorgrogan/status/2138049333312586137) and his [list of Patoshi blocks](https://github.com/jconorgrogan/satoshi-bitcoin-ledger). Timo Hanke has published [a paper](https://arxiv.org/abs/2612.50696) with the same pattern and the same conclusion, and he tested it on real 9600 GTs.

## Check it yourself

```
python3 code/verify.py
```

No need to install anything, it takes a few seconds and recomputes every number below. The output is in [`code/verify_output.txt`](code/verify_output.txt).

This checks the pairs in the list. To check that none is missing you need to re-hash the full ranges, see the end.

## How it works

- Patoshi only used 5 ranges of 163,840,000 nonces (0, 2, 3, 4 and 5). [Lerner](https://bitslog.com/2020/08/22/the-patoshi-mining-machine/) found that in 2020.
- I took the 19,576 Patoshi blocks up to 32,255 (when the difficulty was still 1) and re-hashed the whole range of each block, to find the other nonces that would have worked too.
- That gives [398 pairs](data/pairs_398.csv): the nonce he published vs another valid one in the same range.

Cut each range in 8 waves of 20,480,000 nonces, which is 2,048 threads x 10,000 nonces.

| | Pairs | What you see |
|---|---|---|
| Other nonce in a higher wave | 0 | c.163 expected if he did the waves in a random order |
| Other nonce in a lower wave | 347 | c.330 expected |
| Other nonce in the same wave | 51 | the published one has the higher last four digits in 47 of 51 |

So the higher waves win over the lower ones, and inside a wave the higher last four digits win. Either he counted down and kept the first one he found, or he counted up and kept the last one. Both give the same result.

Control: if the two nonces are in different waves, the last four digits should not matter. They do not (177 of 347).

## Is it luck?

I used 18 of the 51 to find the pattern and it then worked on 29 of the other 33. There is a c.1 in 400 chance to get this by luck.

This is the strict version, as a published nonce ending in 9,000 will almost always be the higher one. It is on 28 of 32, leaving out the one test pair where the other nonce is above. Against a simple coin toss it would be 1 in 183,000, which is too generous. Neither includes the other layouts I looked at before finding this one, which is why I kept the 33 apart.

## What else could it be?

**A PS3 or a CPU.** Splitting a wave between a few processors only works for 26 to 34 of the 51 pairs, vs c.26 by chance.

**Another thread length.** The best of all the other lengths from 2 to 300,000 gets to 40 of 51.

**Another card.** With 256 threads on each processor, 8 processors is what fits the best over the 398 pairs:

| Processors | 1 | 2 | 3 | 4 | 6 | 7 | **8** | 10 | 12 | 14 | 16 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pairs that do not work | 16 | 13 | 13 | 7 | 9 | 7 | **4** | 17 | 21 | 18 | 24 | 44 |

A 9600 GT has 8 processors.

**Speed.** The extraNonce and the timestamps give 11.3 to 11.5 seconds per range, so c.14.5 MH/s ([kmad](https://github.com/kmad/patoshi-clock-forensics) did this first). It uses consecutive Patoshi blocks and the c.5 minutes he leaves between them. On paper a 9600 GT can do c.16 at most, a 9800 GT c.26 and a 9800 GTX c.33.

## What it does not prove

- The pairs show 2,048 groups of 10,000 nonces. That each group is one GPU thread is the natural reading, but not a proof.
- They do not give you the card either. 16 processors x 128 threads, 4 x 512 or 32 x 64 give exactly the same result.
- One card per range is the simplest explanation, but it is an assumption.
- Four pairs do not work (blocks 543, 8,073, 11,892 and 21,893). I expected none. Hanke gets the same four on his cards.
- The maximum speeds are calculated, not measured.
- That Patoshi is Satoshi is an assumption, even if a common one.
- It relies on Conor's list being right. A few blocks could be wrong.

## Files

| File | What is in it |
|---|---|
| `data/pairs_398.csv` | The 398 pairs, with the wave, the last four digits and which ones I used to find or test the pattern |
| `data/patoshi_blocks.csv.gz` | Header and published nonce of the 19,576 blocks |
| `data/all_blocks_0_55000.csv.gz` | Time, difficulty, nonce and extraNonce of every block up to 55,000, for the speed and the network numbers |
| `code/verify.py` | Recomputes everything |
| `code/scan.c` | Small scanner to re-hash any range yourself |

To redo one block, take its header from `patoshi_blocks.csv.gz` and the start of its range (range number x 163,840,000):

```
gcc -O3 -march=native -fopenmp code/scan.c -o scan
./scan <header> <start> 163840000
```

Nonces are written as big-endian numbers everywhere.

## Licence

MIT. The block list and the block data come from Conor Grogan's [repo](https://github.com/jconorgrogan/satoshi-bitcoin-ledger), also MIT.
