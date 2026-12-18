() => {
  const m = window.model;
  if (!m || !m.product) return null;
  const num = t => { if (t == null) return null; if (typeof t === "number") return t;
    const v = parseFloat(String(t).replace(/[^\d,]/g, "").replace(",", ".")); return isNaN(v) ? null : v; };
  const p = m.product, s = p.seller || {};
  const mk = (name, id, list, finals, buybox) => {
    const vals = finals.map(num).filter(v => v && v > 0);
    return { seller: name, seller_id: String(id || ""), list_price: num(list), final_price: vals.length ? Math.min(...vals) : null, is_buybox: buybox, in_stock: true };
  };
  const sellers = [mk(s.nickName || s.businessName, s.id, p.displayPriceNumber || p.displayPrice, [p.displayPriceNumber, p.finalPrice, p.price, p.instantDiscountedPrice], true)];
  for (const o of ((m.unificationInfo || {}).otherSellersProducts) || []) {
    sellers.push(mk(o.sellerNickName, o.sellerId, o.displayPrice, [o.displayPrice, o.price, o.finalPrice], false));
  }
  const barcodes = [...new Set((JSON.stringify({ p: m.product, s: m.skus, d: m.data && m.data.product }).match(/"gtin":"(\d{8,14})"/g) || []).map(x => x.replace(/\D/g, "")))];
  const ld = m.jsonLDProduct || {};
  return {
    title: p.title || p.name || document.title, brand: (m.jsonLDProduct && m.jsonLDProduct.brand && m.jsonLDProduct.brand.name) || "", product_code: String(p.groupId || ""),
    category: (p.categoryName || ""), barcodes, images: [].concat(ld.image || []),
    rating: null, rating_count: null, favorite_count: null, sellers,
  };
}
