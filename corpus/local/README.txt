地方细则目录约定
================

1. 路径：corpus/local/<省>/<法规名>.md
   例：corpus/local/江苏/江苏省工资支付条例.md

2. 每份文件的 frontmatter 必须带：
   law_id: local_<省拼音>_<slug>
   short_name: ...
   law_name: ...
   scope: <省>          # 例如 江苏；必须和目录名一致

3. 正文格式与 corpus/national/ 相同：一级标题 + "## 第X条"。

4. 新增地方细则后必须依次运行：
   python scripts/build_index.py
   python scripts/build_embeddings.py
   否则索引/向量会过期。

5. 本目录目前为空（只有本说明和 .gitkeep）。没有收录地方细则时，
   检索只返回全国法，并在结果里标明“地方性法规库暂未收录”。

6. 注意：本文件是 .txt，不要改成 .md，否则会被检索层当成法规解析。
