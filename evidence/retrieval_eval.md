# Retrieval evaluation (spacy-md, 32 labelled queries, 60 books)

| # | Type | Query | Expected | Top-3 returned (score) | Rank |
|---|---|---|---|---|---|
| 1 | overlap | a cozy whodunit on a tea plantation | B013 | B013 (0.53), B024 (0.16), B054 (0.15) | 1 |
| 2 | overlap | learning to stay calm when work becomes overwhelming | B042 | B045 (0.41), B042 (0.26), B031 (0.18) | 2 |
| 3 | overlap | managing money and savings for a first job | B044 | B044 (0.61), B050 (0.26), B031 (0.26) | 1 |
| 4 | overlap | an engineer alone on a damaged space station | B001 | B001 (0.51), B046 (0.27), B002 (0.20) | 1 |
| 5 | overlap | a scientist trying to communicate with a living planet | B002 | B038 (0.31), B002 (0.18), B010 (0.16) | 2 |
| 6 | overlap | a robot repair scavenger in a future city | B004 | B004 (0.41), B057 (0.17), B001 (0.16) | 1 |
| 7 | overlap | dragons and a magical crown | B006 | B006 (0.49), B060 (0.23), B053 (0.14) | 1 |
| 8 | overlap | a witch who controls the sea | B007 | B007 (0.56), B009 (0.14), B037 (0.13) | 1 |
| 9 | overlap | a murder in a foggy harbour town | B011 | B011 (0.48), B018 (0.17), B020 (0.16) | 1 |
| 10 | overlap | a crime that happens in a room locked from inside | B014 | B014 (0.63), B034 (0.27), B019 (0.21) | 1 |
| 11 | overlap | hackers attacking the electricity grid | B016 | B016 (0.40), B055 (0.22), B008 (0.13) | 1 |
| 12 | overlap | a spy chased through Mumbai | B017 | B017 (0.38), B055 (0.24), B046 (0.23) | 1 |
| 13 | overlap | penpals who fall in love through letters | B021 | B021 (0.50), B027 (0.20), B036 (0.19) | 1 |
| 14 | overlap | competing bakeries that fall in love | B024 | B024 (0.31), B023 (0.22), B035 (0.14) | 1 |
| 15 | overlap | India and Pakistan partition 1947 | B028 | B028 (0.54), B026 (0.17), B050 (0.15) | 1 |
| 16 | overlap | cracking enemy codes during world war two | B030 | B030 (0.32), B027 (0.25), B006 (0.23) | 1 |
| 17 | overlap | a haunted house with whispering walls | B031 | B031 (0.50), B044 (0.19), B058 (0.13) | 1 |
| 18 | overlap | black holes and the big bang explained simply | B036 | B036 (0.57), B012 (0.17), B056 (0.12) | 1 |
| 19 | overlap | introduction to python programming for beginners | B051 | B051 (0.63), B036 (0.28), B012 (0.19) | 1 |
| 20 | overlap | chatbots and large language models | B054 | B054 (0.66), B030 (0.12), B025 (0.12) | 1 |
| 21 | overlap | a bedtime story about an elephant | B058 | B058 (0.68), B060 (0.24), B031 (0.18) | 1 |
| 22 | overlap | a cricket captain's life story | B047 | B047 (0.45), B046 (0.15), B026 (0.11) | 1 |
| 23 | overlap | climate change and monsoons | B038 | B038 (0.68), B008 (0.25), B032 (0.18) | 1 |
| 24 | overlap | building good daily habits | B041 | B041 (0.59), B044 (0.20), B049 (0.13) | 1 |
| 25 | paraphrase | talking to extraterrestrials for the first time | B002;B003 | B036 (0.23), B060 (0.23), B054 (0.21) | >5 |
| 26 | paraphrase | a sleuth rodent hunting for stolen food | B059 | B013 (0.21), B055 (0.20), B009 (0.18) | >5 |
| 27 | paraphrase | an anxious ghost story set in a deserted clinic | B034 | B034 (0.26), B001 (0.20), B060 (0.18) | 1 |
| 28 | paraphrase | lovers reunited on an Italian citrus estate | B023 | B013 (0.20), B023 (0.18), B024 (0.17) | 2 |
| 29 | paraphrase | sea creatures that might be smart | B040 | B040 (0.31), B007 (0.25), B060 (0.24) | 1 |
| 30 | paraphrase | a garage company that almost went bankrupt | B050 | B050 (0.40), B044 (0.39), B031 (0.26) | 1 |
| 31 | paraphrase | a deaf musician who wrote orchestral pieces | B048 | B048 (0.30), B012 (0.15), B059 (0.13) | 1 |
| 32 | paraphrase | a passenger ship crossing the galaxy for centuries | B005 | B005 (0.23), B009 (0.17), B040 (0.15) | 1 |

**Hit@1 = 0.84 (27/32) | Hit@3 = 0.94 (30/32) | MRR@5 = 0.89 | median query latency = 3.4 ms**  
**Hit@3[overlap] = 1.00 (24/24) | Hit@3[paraphrase] = 0.75 (6/8)**
