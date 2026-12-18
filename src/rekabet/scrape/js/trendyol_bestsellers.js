() => {
  const d = (window["__single-search-result__PROPS"] || {}).data || {};
  return (d.products || []).map((p, i) => ({
    rank: i + 1, url: new URL(p.url, location.origin).href.split("?")[0], brand: p.brand || "", name: p.name || "",
    price: p.price ? (p.price.discountedPrice || p.price.current) : null, image: (p.images && p.images[0]) || p.image || "",
    reviews: p.ratingScore ? p.ratingScore.totalCount : null, rating: p.ratingScore ? p.ratingScore.averageRating : null,
    category: p.category ? p.category.name : "", seller_id: String(p.merchantId || ""),
  }));
}
