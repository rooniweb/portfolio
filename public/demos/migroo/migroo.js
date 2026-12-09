// Recherche hybride de Migroo, rejouée dans le navigateur.
// Mêmes étapes que src/retrieve/hybrid.py : BM25 (rank_bm25.BM25Okapi) + dense (cosinus),
// fusion RRF (k = 60), top 5 extraits, dédoublonnage par parent, filtre par propriétaire.
(function (root) {
  "use strict";

  // --- BM25 : tokenizer et formules de rank_bm25 (k1 = 1.5, b = 0.75, epsilon = 0.25) ---
  function tokenizeBM25(text) {
    return text.toLowerCase().match(/[\p{L}\p{N}\p{M}_]+/gu) || [];
  }

  function BM25(corpus, k1, b, epsilon) {
    this.k1 = k1 === undefined ? 1.5 : k1;
    this.b = b === undefined ? 0.75 : b;
    this.epsilon = epsilon === undefined ? 0.25 : epsilon;
    this.docFreqs = [];
    this.docLen = [];
    var nd = new Map(), numDoc = 0;
    for (var i = 0; i < corpus.length; i++) {
      var doc = corpus[i], freqs = new Map();
      this.docLen.push(doc.length);
      numDoc += doc.length;
      for (var j = 0; j < doc.length; j++) freqs.set(doc[j], (freqs.get(doc[j]) || 0) + 1);
      this.docFreqs.push(freqs);
      freqs.forEach(function (_, w) { nd.set(w, (nd.get(w) || 0) + 1); });
    }
    this.corpusSize = corpus.length;
    this.avgdl = numDoc / corpus.length;
    this.nd = nd;
    this.idf = new Map();
    var idfSum = 0, negatives = [], self = this;
    nd.forEach(function (freq, w) {
      var idf = Math.log(self.corpusSize - freq + 0.5) - Math.log(freq + 0.5);
      self.idf.set(w, idf);
      idfSum += idf;
      if (idf < 0) negatives.push(w);
    });
    var eps = this.epsilon * (idfSum / nd.size);
    negatives.forEach(function (w) { self.idf.set(w, eps); });
  }
  BM25.prototype.scores = function (query) {
    var out = new Array(this.corpusSize).fill(0), detail = [];
    for (var qi = 0; qi < query.length; qi++) {
      var q = query[qi], idf = this.idf.get(q) || 0, parts = [];
      for (var d = 0; d < this.corpusSize; d++) {
        var f = this.docFreqs[d].get(q) || 0;
        var part = idf * (f * (this.k1 + 1) / (f + this.k1 * (1 - this.b + this.b * this.docLen[d] / this.avgdl)));
        out[d] += part;
        parts.push(part);
      }
      detail.push({ token: q, idf: idf, df: this.nd.get(q) || 0, parts: parts });
    }
    return { scores: out, detail: detail };
  };

  // --- Embeddings de démonstration (LSA), projection identique au script Python ---
  function lsaTokens(text, stop) {
    var t = text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
    var words = t.match(/[a-z0-9]+/g) || [], out = [];
    for (var i = 0; i < words.length; i++) {
      var w = words[i];
      if (w.length < 2 || stop.has(w)) continue;
      if (w.length > 3 && w.charAt(w.length - 1) === "s") w = w.slice(0, -1);
      out.push(w);
    }
    return out;
  }

  function Embedder(index) {
    this.stop = new Set(index.stop);
    this.vocab = new Map(index.vocab.map(function (w, i) { return [w, i]; }));
    this.idf = index.idf;
    this.comps = index.comps;
    this.mu = index.pca_mu;
    this.pca = index.pca;
  }
  Embedder.prototype.embed = function (text) {
    var toks = lsaTokens(text, this.stop), tf = new Map(), known = [], unknown = [];
    for (var i = 0; i < toks.length; i++) {
      var id = this.vocab.get(toks[i]);
      if (id === undefined) { unknown.push(toks[i]); continue; }
      known.push(toks[i]);
      tf.set(id, (tf.get(id) || 0) + 1);
    }
    var v = new Map(), norm = 0, self = this;
    tf.forEach(function (c, id) { var x = (1 + Math.log(c)) * self.idf[id]; v.set(id, x); norm += x * x; });
    norm = Math.sqrt(norm);
    var z = this.comps.map(function (row) {
      var s = 0;
      v.forEach(function (x, id) { s += row[id] * (norm ? x / norm : 0); });
      return s;
    });
    var nz = Math.sqrt(z.reduce(function (a, x) { return a + x * x; }, 0));
    var e = z.map(function (x) { return nz ? x / nz : 0; });
    return { vector: e, tokens: known, unknown: unknown };
  };
  Embedder.prototype.project = function (e) {
    var c = e.map(function (x, i) { return x - this.mu[i]; }, this);
    return this.pca.map(function (row) { return row.reduce(function (a, x, i) { return a + x * c[i]; }, 0); });
  };

  function cosine(a, b) {
    var s = 0;
    for (var i = 0; i < a.length; i++) s += a[i] * b[i];
    return s;
  }

  // --- Recherche hybride complète ---
  function Retriever(index) {
    this.index = index;
    this.children = index.children;
    this.parents = new Map(index.parents.map(function (p) { return [p.id, p]; }));
    this.bm25 = new BM25(this.children.map(function (c) { return tokenizeBM25(c.text); }));
    this.embedder = new Embedder(index);
  }
  Retriever.prototype.retrieve = function (query, owner) {
    var r = this.index.reglages, kids = this.children;
    var allowed = function (c) { return owner == null || c.owner === "global" || c.owner === owner; };

    var qTokens = tokenizeBM25(query);
    var bm = this.bm25.scores(qTokens);
    var q = this.embedder.embed(query);
    var cos = kids.map(function (c) { return cosine(q.vector, c.emb); });

    var order = kids.map(function (_, i) { return i; });
    // Dense : les top_k plus proches (comme Qdrant), filtrés par propriétaire
    var dense = order.filter(function (i) { return allowed(kids[i]); })
      .sort(function (a, b) { return cos[b] - cos[a]; }).slice(0, r.top_k_dense);
    // BM25 : tri global, arrêt au premier score nul, filtre propriétaire
    var bmSorted = order.slice().sort(function (a, b) { return bm.scores[b] - bm.scores[a]; }), bmList = [];
    for (var i = 0; i < bmSorted.length && bmList.length < r.top_k_bm25; i++) {
      var d = bmSorted[i];
      if (bm.scores[d] <= 0) break;
      if (allowed(kids[d])) bmList.push(d);
    }
    // RRF : chaque liste apporte 1 / (k + rang)
    var fused = new Map();
    [dense, bmList].forEach(function (lst, li) {
      lst.forEach(function (d, rank) {
        if (!fused.has(d)) fused.set(d, { idx: d, score: 0, rankDense: null, rankBm25: null, partDense: 0, partBm25: 0 });
        var f = fused.get(d), part = 1 / (r.rrf_k + rank + 1);
        f.score += part;
        if (li === 0) { f.rankDense = rank + 1; f.partDense = part; } else { f.rankBm25 = rank + 1; f.partBm25 = part; }
      });
    });
    var fusedList = Array.from(fused.values()).sort(function (a, b) { return b.score - a.score; });
    var top = fusedList.slice(0, r.top_k_final), seen = new Set(), contexts = [];
    for (var t = 0; t < top.length; t++) {
      var child = kids[top[t].idx];
      if (seen.has(child.parent)) { top[t].dedup = true; continue; }
      seen.add(child.parent);
      contexts.push({ child: child, parent: this.parents.get(child.parent), score: top[t].score });
    }
    return {
      query: query, owner: owner, qTokens: qTokens, bm25: bm, embedding: q, cos: cos,
      qxy: this.embedder.project(q.vector), dense: dense, bm25List: bmList,
      fused: fusedList, top: top, contexts: contexts,
    };
  };

  var api = { BM25: BM25, tokenizeBM25: tokenizeBM25, lsaTokens: lsaTokens, Embedder: Embedder, Retriever: Retriever };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Migroo = api;
})(typeof window !== "undefined" ? window : this);
