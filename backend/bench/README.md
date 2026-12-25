# Does the Explorer find more?

On the live web nobody knows all the right pages, so nobody can say what a search missed. This test uses a small web
where the right answers are known: research papers, with real citations as links and real tags as questions.
A page is right for a question if people gave it that tag.

## Run it

```bash
git clone https://github.com/js05212/citeulike-a      # for tuning
git clone https://github.com/js05212/citeulike-t      # for the final check
cd backend && pip install numpy scipy
OPENBLAS_NUM_THREADS=1 python -m bench.run ../citeulike-t --questions 100 --pages 400
```

The data is from Wang, Chen and Li, "Collaborative Topic Regression with Social Regularization for Tag
Recommendation" (IJCAI 2013). It is not copied into this repository.

## What makes it like the web

- Three search engines. Each knows only a part of the pages, and 15% of pages are in none of them.
- The judge that says "this page is good" is wrong at times: it misses 10% of good pages and accepts 2% of bad ones.
- The Explorer sees only what a live search shows: a title, a short snippet, and the text of a link. The focused crawler
  gets more help than that (true word rarity and a snippet for every link), so the comparison does not favour us there.

## Result on citeulike-t (25,975 pages, 100 questions)

Weights were learned on citeulike-a only.

| Pages opened | 25 | 50 | 100 | 200 | 400 | Searches |
| --- | --- | --- | --- | --- | --- | --- |
| Normal search | 15.7% | 24.7% | 32.8% | 39.2% | 44.5% | 40 |
| Agent loop | 13.4% | 21.1% | 29.9% | 36.5% | 41.3% | 61 |
| Focused crawler | 17.2% | 26.1% | 35.3% | 44.3% | 51.2% | 52 |
| **Explorer** | 16.2% | 26.6% | 36.9% | 45.9% | 54.8% | 150 |

Explorer minus the others at 400 pages, with 95% ranges: normal search +10.3 points (7.7 to 13.0), agent loop
+13.5 (11.5 to 15.6), focused crawler +3.6 (2.0 to 5.2). At 50 pages the crawler is level within the error
(+0.5, from -0.7 to +1.7).

We ran this set three times, because live use showed two bugs after the first run: repeated searches, and filler words
such as "also" used as search words. The first, untouched run gave 53.9% at 400 pages and a lead of 2.8 points (1.1 to 4.4)
over the crawler. Treat that as the most careful number.

## What to keep in mind

- The Explorer uses about three times as many searches. That is free here, but not with a paid search API.
- The product opens at most 15 or 60 pages for a question, where the lead is small.
- Papers with citations are not the whole web. Shops, news and forums may behave differently.
- The "agent loop" here follows fixed rules. It is not a commercial AI research product, and we did not test one.

## What did not work, and was removed

- Searches aimed at "blind spots", and a bandit that picks the best kind of search. Neither beat fixed turns.
- Saying how complete the search is. A Chao1 estimate, used in recent papers, said 90% when about 25% was found. So Axon
  shows only how many of the last pages helped, never "90% complete".

## What is not new

Focused crawling and going through bad pages to reach good ones ("tunnelling") are from around 2000. Growing a search
with words from good results is older still. In a short search we found no published method with this exact mix, which
is not proof that there is none.
