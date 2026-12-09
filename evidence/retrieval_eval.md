# Retrieval evaluation (minilm, 32 labelled queries, 60 books)

| # | Type | Query | Expected | Top-3 returned (score) | Rank |
|---|---|---|---|---|---|
| 1 | overlap | a cozy whodunit on a tea plantation | B013 | B013 (0.64), B008 (0.36), B025 (0.32) | 1 |
| 2 | overlap | learning to stay calm when work becomes overwhelming | B042 | B042 (0.67), B045 (0.55), B041 (0.26) | 1 |
| 3 | overlap | managing money and savings for a first job | B044 | B044 (0.56), B041 (0.28), B050 (0.22) | 1 |
| 4 | overlap | an engineer alone on a damaged space station | B001 | B001 (0.47), B046 (0.25), B014 (0.21) | 1 |
| 5 | overlap | a scientist trying to communicate with a living planet | B002 | B003 (0.53), B001 (0.38), B040 (0.37) | >5 |
| 6 | overlap | a robot repair scavenger in a future city | B004 | B004 (0.47), B057 (0.40), B054 (0.25) | 1 |
| 7 | overlap | dragons and a magical crown | B006 | B006 (0.63), B009 (0.48), B007 (0.38) | 1 |
| 8 | overlap | a witch who controls the sea | B007 | B007 (0.74), B006 (0.38), B029 (0.38) | 1 |
| 9 | overlap | a murder in a foggy harbour town | B011 | B011 (0.67), B013 (0.40), B020 (0.37) | 1 |
| 10 | overlap | a crime that happens in a room locked from inside | B014 | B014 (0.52), B031 (0.39), B034 (0.32) | 1 |
| 11 | overlap | hackers attacking the electricity grid | B016 | B016 (0.35), B055 (0.31), B030 (0.23) | 1 |
| 12 | overlap | a spy chased through Mumbai | B017 | B017 (0.61), B012 (0.27), B016 (0.26) | 1 |
| 13 | overlap | penpals who fall in love through letters | B021 | B021 (0.50), B025 (0.30), B024 (0.29) | 1 |
| 14 | overlap | competing bakeries that fall in love | B024 | B024 (0.68), B023 (0.34), B021 (0.30) | 1 |
| 15 | overlap | India and Pakistan partition 1947 | B028 | B028 (0.54), B047 (0.22), B049 (0.16) | 1 |
| 16 | overlap | cracking enemy codes during world war two | B030 | B030 (0.54), B003 (0.28), B016 (0.27) | 1 |
| 17 | overlap | a haunted house with whispering walls | B031 | B031 (0.68), B033 (0.51), B034 (0.43) | 1 |
| 18 | overlap | black holes and the big bang explained simply | B036 | B036 (0.55), B039 (0.22), B003 (0.18) | 1 |
| 19 | overlap | introduction to python programming for beginners | B051 | B051 (0.79), B052 (0.32), B044 (0.29) | 1 |
| 20 | overlap | chatbots and large language models | B054 | B054 (0.67), B004 (0.25), B051 (0.24) | 1 |
| 21 | overlap | a bedtime story about an elephant | B058 | B058 (0.75), B060 (0.37), B008 (0.33) | 1 |
| 22 | overlap | a cricket captain's life story | B047 | B047 (0.81), B046 (0.26), B029 (0.23) | 1 |
| 23 | overlap | climate change and monsoons | B038 | B038 (0.38), B022 (0.37), B028 (0.16) | 1 |
| 24 | overlap | building good daily habits | B041 | B041 (0.77), B045 (0.39), B042 (0.32) | 1 |
| 25 | paraphrase | talking to extraterrestrials for the first time | B002;B003 | B003 (0.36), B054 (0.33), B040 (0.32) | 1 |
| 26 | paraphrase | a sleuth rodent hunting for stolen food | B059 | B059 (0.48), B035 (0.35), B017 (0.28) | 1 |
| 27 | paraphrase | an anxious ghost story set in a deserted clinic | B034 | B034 (0.52), B033 (0.50), B031 (0.45) | 1 |
| 28 | paraphrase | lovers reunited on an Italian citrus estate | B023 | B023 (0.47), B021 (0.38), B024 (0.36) | 1 |
| 29 | paraphrase | sea creatures that might be smart | B040 | B040 (0.56), B007 (0.33), B058 (0.32) | 1 |
| 30 | paraphrase | a garage company that almost went bankrupt | B050 | B050 (0.40), B004 (0.27), B033 (0.22) | 1 |
| 31 | paraphrase | a deaf musician who wrote orchestral pieces | B048 | B048 (0.67), B047 (0.22), B014 (0.18) | 1 |
| 32 | paraphrase | a passenger ship crossing the galaxy for centuries | B005 | B005 (0.54), B029 (0.45), B003 (0.29) | 1 |

**Hit@1 = 0.97 (31/32) | Hit@3 = 0.97 (31/32) | MRR@5 = 0.97 | median query latency = 79.1 ms**  
**Hit@3[overlap] = 0.96 (23/24) | Hit@3[paraphrase] = 1.00 (8/8)**
