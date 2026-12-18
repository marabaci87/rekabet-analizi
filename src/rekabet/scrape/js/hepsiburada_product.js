async () => {
  const el = document.getElementById("reduxStore");
  if (!el) return null;
  const p = (JSON.parse(el.textContent).productState || {}).product;
  if (!p) return null;
  let listings = p.listings || [];
  try {
    const r = await fetch("/api/v1/product/listings/" + p.sku, { credentials: "include" });
    if (r.ok) { const j = await r.json(); if (j.data && j.data.listings) listings = j.data.listings; }
  } catch (e) {}
  const sellers = listings.map(x => {
    const list = x.prices && x.prices[0] ? x.prices[0].value : null;
    const min = x.minimumPrice ? x.minimumPrice.value : null;
    const vals = [list, min].filter(v => typeof v === "number" && v > 0);
    return { seller: x.merchantName, seller_id: x.merchantId, list_price: list, final_price: vals.length ? Math.min(...vals) : null,
             is_buybox: x.buyboxOrder === 1, in_stock: x.isSalable !== false };
  });
  if (!sellers.some(s => s.is_buybox) && p.merchantName) {
    const b = sellers.find(s => s.seller === p.merchantName); if (b) b.is_buybox = true;
  }
  const barcodes = [...new Set([p.barcode, ...((JSON.stringify(p.variants || []).match(/"barcode":\[?"(\d{8,14})"/g)) || []).map(x => x.replace(/\D/g, ""))].filter(Boolean))];
  return {
    title: [p.brand, p.name].filter(Boolean).join(" "), brand: p.brand || "", product_code: p.sku || "",
    category: (p.categories || []).map(c => c.name || c.displayName || c.categoryName || "").filter(Boolean).join(" > "), barcodes,
    images: [...new Set(JSON.stringify(p).match(/https:\/\/productimages\.hepsiburada\.net\/s\/[^"]+?\.jpg/g) || [])].slice(0, 6),
    rating: p.reviews ? p.reviews.customerReviewScore : null, rating_count: p.reviews ? p.reviews.customerReviewCount : null, favorite_count: null,
    sellers,
  };
}
