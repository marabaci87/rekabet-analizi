() => {
  const S = window.__envoy__SHARED_PROPS || {};
  const p = S.product;
  if (!p) return null;
  const ml = p.merchantListing || {};
  const priceOf = v => {
    const pr = (v && v.price) || {};
    const vals = [pr.discountedPrice, pr.sellingPrice, pr.discountedPriceAfterNoLimitPromotions, pr.couponApplicablePrice]
      .map(x => x && x.value).filter(x => typeof x === "number" && x > 0);
    return { list: pr.originalPrice ? pr.originalPrice.value : null, final: vals.length ? Math.min(...vals) : null };
  };
  const sellers = [];
  if (ml.merchant) {
    const pr = priceOf(ml.winnerVariant);
    sellers.push({ seller: ml.merchant.name, seller_id: String(ml.merchant.id), list_price: pr.list, final_price: pr.final,
                   is_buybox: true, in_stock: !!(ml.winnerVariant && ml.winnerVariant.inStock) });
  }
  for (const m of ml.otherMerchants || []) {
    const prs = (m.variants || []).map(priceOf).filter(x => x.final);
    const best = prs.sort((a, b) => a.final - b.final)[0] || {};
    sellers.push({ seller: m.name, seller_id: String(m.id), list_price: best.list || null, final_price: best.final || null,
                   is_buybox: false, in_stock: (m.variants || []).some(v => v.inStock) });
  }
  const barcodes = [...new Set((JSON.stringify(p).match(/"barcode":"(\d{8,14})"/g) || []).map(x => x.replace(/\D/g, "")))];
  return {
    title: [p.brand && p.brand.name, p.name].filter(Boolean).join(" "),
    brand: p.brand ? p.brand.name : "", product_code: p.productCode || "",
    category: p.category ? p.category.hierarchy : "", barcodes,
    images: p.images || [], rating: p.ratingScore ? p.ratingScore.averageRating : null,
    rating_count: p.ratingScore ? p.ratingScore.totalCount : null, favorite_count: p.favoriteCount || null,
    sellers,
  };
}
