() => {
  const d = (window["__single-search-result__PROPS"] || {}).data || {};
  return {
    total: d.total || 0,
    items: (d.products || []).map(p => ({
      url: new URL(p.url, location.origin).href.split("?")[0],
      id: String(p.id), brand: p.brand || "", name: p.name || "",
      price: p.price ? p.price.current : null, image: p.image || "",
    })),
  };
}
