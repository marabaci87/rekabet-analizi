() => {
  const pl = (window.MORIA || {}).PRODUCTLIST || {};
  const st = (pl[Object.keys(pl)[0]] || {}).STATE || {};
  const prods = (st.data && st.data.products) || [];
  return prods.map((p, i) => {
    const v = (p.variantList || []).find(x => x.isDefault) || (p.variantList || [])[0] || {};
    const li = v.listing || {};
    const img = ((v.images || [])[0] || {}).link || "";
    const vals = [li.priceInfo && li.priceInfo.price, li.minimumPrice].filter(x => typeof x === "number" && x > 0);
    return { ad: !!v.adInfo, rank: i + 1, url: v.url ? new URL(v.url, location.origin).href : "", brand: p.brand || "", name: v.name || "",
             price: vals.length ? Math.min(...vals) : null, image: img.replace("{size}", "500"),
             reviews: p.customerReviewCount || null, rating: p.customerReviewRating || null, category: "",
             seller_id: li.merchantName || "" };
  }).filter(x => x.url && !x.ad);
}
