# P4 性能ハーネスと変更前の計測

- ハーネス: `tests/performance/crawler/`(使い方は measure.py の docstring)。変更前は 4c58ed5 の worktree で計測
- 条件: Web は max_pages=1000・要求間隔の待ちなし、FS は 1万/10万ファイル。OpenSearch ヒープ 512MB。偽 Indexer
- 文書集合の要約値(変更後と一致するはず): Web 3a1efb5b、fs-small 80864cff、fs-large fba171e4
- CI: tests/performance/ は ci_changes.py の規則になく、全件実行になる

## 変更前の要約

```
run	scenario	job_elapsed_s	idle_rss	peak_rss	rss_incr	crawler_cpu_s	os_heap_max	os_heap_mean	os_gc_ms	os_cpu_s	os_cores	jobs_writes(index+delete)	jobs_store_peak_B	search_idle_p50/p95/max	search_crawl_p50/p95/max	search_n	digest8
before	web-small	11.3	58.9	71.2	12.4	10.9	297.5	222.1	0	5.8	0.49	60+1	46466	22.6/54.9/296.8	18.2/23.6/31.1	23	36e392c6
before2	web-small	11.5	59.0	71.3	12.3	11.0	309.8	231.2	0	5.3	0.44	60+1	44780	24.9/65.7/292.9	21.8/34.9/34.9	23	3a1efb5b
before	web-large	13.2	58.9	87.7	28.8	12.5	366.6	270.0	0	5.9	0.42	60+1	54550	25.1/71.5/359.2	17.8/25.8/52.0	27	3a1efb5b
before2	web-large	13.4	58.9	87.6	28.8	12.7	405.5	244.9	31	5.8	0.41	60+1	33469	23.8/63.6/305.8	19.2/28.2/69.5	27	b305554d
before	fs-small	12.9	59.1	63.0	4.0	6.5	393.0	263.2	66	12.2	0.88	509+1	39048	23.9/72.3/287.8	19.5/34.4/40.9	27	80864cff
before2	fs-small	13.3	59.0	63.0	4.0	6.8	396.9	262.3	64	13.9	0.98	509+1	24941	23.6/65.1/278.4	21.8/39.7/41.9	27	80864cff
before	fs-large	109.4	59.0	101.5	42.6	54.3	405.9	271.6	400	71.5	0.65	5010+1	281482	23.4/67.4/290.5	15.5/30.3/87.6	210	fba171e4
before2	fs-large	110.8	58.7	101.4	42.7	54.9	405.9	267.1	351	70.1	0.63	5010+1	267919	24.9/67.5/285.9	15.7/37.3/87.5	213	fba171e4
```
