() => {
  const r = (window.model || {}).searchResults || [];
  return r.map((p, i) => ({
    rank: i + 1, url: p.url ? new URL(p.url, location.origin).href.split("?")[0] : "", brand: p.brand || "",
    name: p.title || "", price: p.displayPrice || null,
    image: (p.imagePath || ((p.imagePathList || [])[0]) || "").replace("{0}", "640"), reviews: p.reviewCount || null, rating: null,
    category: p.categoryName || "", seller_id: p.sellerNickName || "",
  })).filter(x => x.url);
}
