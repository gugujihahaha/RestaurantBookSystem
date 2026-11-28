const app = document.querySelector("#app");
const identity = document.querySelector("#identity");
const notice = document.querySelector("#notice");
const roles = {student: "学生", staff: "档口工作人员", admin: "管理员"};
const states = {
  pending: "待接单", accepted: "已接单", preparing: "备餐中",
  ready: "待取餐", completed: "已完成", cancelled: "已取消", expired: "超时未取",
};
const tabs = {
  student: {account: "个人中心", home: "首页", menu: "点餐", orders: "我的订单", favorites: "我的收藏", stalls: "档口与评价", complaints: "我的投诉"},
  staff: {orders: "订单处理", offers: "供应管理", profile: "档口资料"},
  admin: {stats: "运营统计", stalls: "档口管理", staff: "人员管理", complaints: "投诉处理"},
};
const state = {user: null, tab: "", offers: [], cart: new Map(), stall: "", date: ""};
state.preferences = {};
const slotMs = 15 * 60 * 1000;
let noticeTimer;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[character]));
}

const money = cents => "¥" + (cents / 100).toFixed(2);
const time = value => value.replace("T", " ").slice(0, 16);
const windowText = (start, end) => time(start) + " – " + end.slice(11, 16);
const empty = message => `<p class="panel muted">${message}</p>`;

function localStamp(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

function notify(message, error = false) {
  clearTimeout(noticeTimer);
  notice.textContent = message;
  notice.className = error ? "visible error" : "visible";
  noticeTimer = setTimeout(() => { notice.className = ""; }, 4600);
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body),
  };
  options.headers = {...options.headers};
  if (state.user?.managed_canteen && state.managedWindow) options.headers["X-Window"] = String(state.managedWindow);
  let response;
  try {
    response = await fetch("/api/" + path, options);
  } catch {
    const error = new Error("连接不到服务器，请确认本地服务已启动，再点击重试。");
    error.network = true;
    throw error;
  }
  const value = await response.json();
  if (!response.ok) {
    const error = new Error(value.error);
    error.status = response.status;
    throw error;
  }
  return value;
}

function loginView(register = false) {
  document.querySelector(".top-inner > .workspace-nav")?.remove();
  identity.innerHTML = "";
  app.innerHTML = `<div class="auth-layout"><section class="auth-intro"><small>校园食堂餐品预订</small><h1>校园用餐服务</h1><p>提前预订餐品，按预约时段到档口取餐。</p><ul><li>查看各档口菜单与供应余量</li><li>自选口味、辣度和取餐时间</li><li>跟踪备餐进度，凭取餐码取餐</li></ul><p class="muted">工作人员与管理员使用分配的账号登录，系统根据账号权限进入对应工作台。</p></section>
    <section class="panel login"><h2>${register ? "注册学生账号" : "账号登录"}</h2>
      <form data-form="${register ? "register" : "login"}">
        ${register ? '<label>姓名<input name="name" autocomplete="name" maxlength="60" required></label>' : ""}
        <label>账号<input name="username" autocomplete="username" required minlength="${register ? 4 : 1}" maxlength="40" ${register ? 'pattern="[A-Za-z0-9_]{4,40}" placeholder="4至40位字母、数字或下划线"' : ""}></label>
        <label>密码<input name="password" type="password" autocomplete="${register ? "new-password" : "current-password"}" required minlength="${register ? 5 : 1}" maxlength="100"></label>
        ${register ? '<label>确认密码<input name="confirm_password" type="password" autocomplete="new-password" required minlength="5" maxlength="100"></label>' : ""}
        <button>${register ? "注册并登录" : "登录"}</button>
      </form><p class="auth-switch">${register ? "已有账号？" : "首次使用？"}<button class="secondary" data-auth="${register ? "login" : "register"}">${register ? "返回登录" : "注册学生账号"}</button></p>
    </section></div>`;
}

function option(value, name, selected) {
  return `<option value="${esc(value)}" ${String(value) === String(selected) ? "selected" : ""}>${esc(name)}</option>`;
}

function foodPhoto(name) {
  return {"香酥鸡米花":"campus-0","黄金薯条":"campus-1","盐酥鸡":"campus-2","炸鸡柳":"campus-3","脆皮鸡排":"campus-4","烤肠":"campus-5","章鱼小丸子":"campus-6","炸年糕":"campus-7","香辣鸡翅":"campus-8","芝士薯球":"campus-9","煎饼果子":"campus-10","手抓饼":"campus-11","珍珠奶茶":"campus-12","茉莉奶绿":"campus-13","红豆奶茶":"campus-14","芋泥奶茶":"campus-15","烤奶":"campus-16","桂花乌龙奶茶":"campus-17","百香果绿茶":"campus-18","柠檬红茶":"campus-19","鲜柠檬水":"campus-20","草莓果茶":"campus-21","杨枝甘露":"campus-22","桃桃乌龙茶":"campus-23","红豆双皮奶":"campus-24","芒果布丁":"campus-25","烧仙草":"campus-26","红豆西米露":"campus-27","原味蛋挞":"campus-28","巧克力华夫饼":"campus-29","香菇滑鸡饭":"dish-0","红烧排骨饭":"dish-1","麻婆豆腐盖饭":"dish-2","木耳肉片盖饭":"dish-3","地三鲜盖饭":"dish-4","冬瓜肉丸汤":"dish-5","玉米排骨汤":"dish-6","菌菇豆腐汤":"dish-7","西红柿蛋汤":"dish-8","香菇鸡汤面":"dish-9","番茄鸡蛋面":"dish-10","葱油拌面":"dish-11","炸酱面":"dish-12","酸菜肉丝面":"dish-13","鲜肉小笼包":"dish-14","白菜猪肉水饺":"dish-15","韭菜鸡蛋水饺":"dish-16","宫保鸡丁盖饭":"kungpao","土豆炖牛肉盖饭":"beef-potato","鱼香肉丝盖饭":"pork-rice","照烧鸡腿饭":"chicken", "番茄炒蛋盖饭":"tomato", "紫菜蛋花汤":"soup",
    "红烧牛肉面":"noodles", "鲜肉馄饨":"wonton", "香菇青菜包":"buns"}[name];
}

function saveCart() {
  if (!state.user) return;
  try {
    localStorage.setItem("canteen-cart-" + state.user.id, JSON.stringify({items:[...state.cart], pickup:state.pickup || "", preferences:state.preferences, pendingOrder:state.pendingOrder}));
  } catch { /* 浏览器存储不可用时继续支持本次会话。 */ }
}

function mealName(offer) {
  const hour = Number(offer.pickup_from.slice(11,13));
  return hour < 10 ? "早餐" : hour < 15 ? "午餐" : "晚餐";
}

function foodCategory(name) {
  if (/奶茶|奶绿|烤奶|果茶|红茶|绿茶|柠檬水|乌龙茶|杨枝甘露/.test(name)) return "茶饮";
  if (/双皮奶|布丁|仙草|西米露|蛋挞|华夫/.test(name)) return "甜品";
  if (/鸡米花|薯|盐酥|鸡柳|鸡排|烤肠|丸子|年糕|鸡翅|煎饼|手抓/.test(name)) return "小食";
  if (/汤/.test(name) && !/馄饨/.test(name)) return "汤羹";
  if (/面|馄饨|包|饺/.test(name)) return "面点";
  return "米饭";
}

function isFavorite(stall, name = "") {
  return (state.community?.favorites || []).some(item => item.stall_id === stall && item.dish_name === name);
}

function favoriteHeart(offer) {
  const saved = isFavorite(offer.stall_id, offer.name);
  return `<button class="favorite-heart" data-favorite="${offer.stall_id}" data-dish="${esc(offer.name)}" aria-label="${saved ? "取消收藏" : "收藏"}${esc(offer.name)}" title="${saved ? "取消收藏" : "收藏"}" aria-pressed="${saved}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/></svg></button>`;
}

function favoriteButton(stall, name = "") {
  const saved = isFavorite(stall, name);
  return `<button class="secondary" data-favorite="${stall}" data-dish="${esc(name)}" aria-pressed="${saved}">${saved ? "已收藏" : "收藏"}</button>`;
}

function communityView(favoritesOnly = false) {
  const data = state.community;
  const stalls = data.stalls.filter(stall => !favoritesOnly || data.favorites.some(item => item.stall_id === stall.id));
  return `<h2>${favoritesOnly ? "我的收藏" : "档口与评价"}</h2><div class="stack">${stalls.map(stall => {
    const reviews = data.reviews.filter(review => review.stall_id === stall.id);
    const average = reviews.length ? (reviews.reduce((sum, review) => sum + review.food, 0) / reviews.length).toFixed(1) : null;
    const dishes = data.favorites.filter(item => item.stall_id === stall.id && item.dish_name);
    return `<article class="panel"><div class="between"><h3>${esc(stall.name)}</h3>${favoriteButton(stall.id)}</div>
      <p>位置 · ${esc(stall.location || "档口尚未填写")}</p><p>营业时间 · ${esc(stall.hours || "档口尚未填写")}</p>
      <p>取餐说明 · ${esc(stall.instructions || "按订单预约时段到档口出示取餐码")}</p>
      <p>${average ? "最近评价餐品均分 " + average + " / 5 · " + reviews.length + " 条" : "暂无评价"}</p>
      ${dishes.map(item => `<div class="between"><span>${esc(item.dish_name)}</span>${favoriteButton(stall.id,item.dish_name)}</div>`).join("")}
      <button class="secondary" data-open-menu="${stall.id}">查看供应菜单</button>
      <details><summary>查看评价（${reviews.length}）</summary>${reviews.map(review => `<div class="review-entry"><small>${esc(review.order_date)} · 已完成订单</small><p>餐品 ${review.food} / 5 · 服务 ${review.service} / 5</p><p>${esc(review.comment)}</p></div>`).join("") || "暂无评价"}</details></article>`;
  }).join("") || empty("还没有收藏，可在菜单中收藏餐品或档口。")}</div>`;
}

function homeView() {
  const available = state.offers.filter(offer => offer.remaining > 0 && new Date(offer.cutoff) > new Date());
  const unique = [...new Map(available.filter(offer => foodPhoto(offer.name)).map(offer => [offer.name,offer])).values()];
  const lead = unique.find(offer => offer.name === "番茄炒蛋盖饭") || unique.find(offer => foodCategory(offer.name) === "米饭") || unique[0];
  const card = offer => `<article class="home-food-wrap">${favoriteHeart(offer)}<button class="home-food" data-home-offer="${offer.id}"><div><img src="/assets/${foodPhoto(offer.name)}.jpg" alt="${esc(offer.name)}" loading="lazy"><small>图片仅供参考</small></div><span><strong>${esc(offer.name)}</strong><small>${esc(offer.canteen)} · ${mealName(offer)}</small><b>${money(offer.price)}</b></span></button></article>`;
  const drink = unique.find(offer => foodCategory(offer.name) === "茶饮");
  const featured = [lead, drink].filter(Boolean);
  return `<div class="food-home"><div class="home-heading"><div><p>好好吃饭，从这一餐开始</p><h1>今天，想吃点什么？</h1><span>饭菜、面点、小食与茶饮，提前选好，到点取餐。</span></div><button class="secondary" data-tab="menu">浏览全部餐品 <span aria-hidden="true">↗</span></button></div><section class="home-feature" aria-label="餐品展示">${featured.map(offer => `<button class="feature-tile" data-home-offer="${offer.id}"><img src="/assets/${foodPhoto(offer.name)}.jpg" alt="${esc(offer.name)}"><span><strong>${esc(offer.name)}</strong><small>${esc(offer.canteen)} · ${money(offer.price)} · 查看餐品 →</small></span></button>`).join("")}</section>
    <div class="home-canteens">${["一食堂","二食堂","小时代食堂"].map(name => `<button data-home-canteen="${name}"><strong>${name}</strong><span>${name === "小时代食堂" ? "一楼 · 小食、茶饮、甜品" : "一楼 / 二楼 · 饭菜、面点、小食"} →</span></button>`).join("")}</div>
    ${[["饭菜与面点",["米饭","面点"]],["小食与甜品",["小食","甜品"]],["奶茶与果茶",["茶饮"]]].map(([title,categories]) => {
      const items = categories.flatMap(category => unique.filter(offer => foodCategory(offer.name) === category).slice(0, categories.length > 1 ? 4 : 8));
      return items.length ? `<section class="home-food-section"><div class="section-heading"><h2>${title}</h2><button class="secondary" data-home-category="${categories[0]}">查看菜单 →</button></div><div class="home-food-grid">${items.map(card).join("")}</div></section>` : "";
    }).join("")}</div>`;
}

function menuView() {
  const registered = state.community?.stalls || [];
  const stalls = new Map(registered.filter(stall => (!state.canteen || stall.canteen === state.canteen) && (!state.floor || stall.floor === Number(state.floor))).map(stall => [stall.id, stall.name]));
  const dates = [...new Set(state.offers.map(offer => offer.pickup_from.slice(0, 10)))].sort();
  if (!dates.includes(state.date)) {
    const bookable = state.offers.find(offer => offer.remaining > 0 && new Date(offer.cutoff) > new Date());
    state.date = bookable ? bookable.pickup_from.slice(0,10) : dates[0] || "";
  }
  const meals = [...new Set(state.offers.filter(offer => offer.pickup_from.startsWith(state.date)).map(mealName))];
  if (!meals.includes(state.meal)) state.meal = meals[0] || "";
  const canteens = [...new Set(registered.map(stall => stall.canteen).filter(Boolean))];
  const floors = [...new Set(registered.filter(stall => !state.canteen || stall.canteen === state.canteen).map(stall => stall.floor))].sort();
  const visible = state.offers.filter(offer =>
    (!state.canteen || offer.canteen === state.canteen) &&
    (!state.floor || offer.floor === Number(state.floor)) &&
    (!state.stall || offer.stall_id === Number(state.stall)) &&
    offer.pickup_from.startsWith(state.date) && mealName(offer) === state.meal &&
    (!state.search || offer.name.includes(state.search) || offer.stall_name.includes(state.search)) &&
    (!state.category || foodCategory(offer.name) === state.category) &&
    (!state.availableOnly || (offer.remaining > 0 && new Date(offer.cutoff) > new Date())));
  if (state.sort === "price-up") visible.sort((a, b) => a.price - b.price);
  if (state.sort === "price-down") visible.sort((a, b) => b.price - a.price);
  const groups = new Map();
  for (const offer of visible) {
    if (!groups.has(offer.stall_id)) groups.set(offer.stall_id, []);
    groups.get(offer.stall_id).push(offer);
  }
  const row = offer => {
    const closed = new Date(offer.cutoff) <= new Date() || offer.remaining === 0;
    return `<li class="menu-row">
      <div class="food-art">${foodPhoto(offer.name) ? `<img src="/assets/${foodPhoto(offer.name)}.jpg" alt="${esc(offer.name)}参考图" loading="lazy"><span class="photo-caption">图片仅供参考</span>` : `<span class="photo-pending">${foodCategory(offer.name)}<br>档口实拍待补充</span>`}</div>
      <div>
        <h3>${esc(offer.name)}</h3><span class="food-category">${foodCategory(offer.name)}</span>${favoriteButton(offer.stall_id,offer.name)}<details class="food-detail"><summary>餐品与供应详情</summary><dl><dt>取餐档口</dt><dd>${esc(offer.stall_name)}</dd><dt>单价</dt><dd>${money(offer.price)} / 份</dd><dt>可预订数量</dt><dd>${offer.remaining} 份</dd><dt>预订截止</dt><dd>${time(offer.cutoff)}</dd><dt>取餐窗口</dt><dd>${windowText(offer.pickup_from, offer.pickup_to)}</dd></dl><p>图片为网络参考图，配菜与份量以档口实际供应为准。饮食禁忌请在预订前向档口确认。</p></details>
        <small>取餐 ${windowText(offer.pickup_from, offer.pickup_to)}<br>预订截止 ${time(offer.cutoff)}</small>
      </div>
      <div class="menu-amount"><strong>${money(offer.price)}</strong><small>余 ${offer.remaining} 份</small></div>
      <div class="menu-action">
        <input class="qty" aria-label="${esc(offer.name)}数量" id="qty-${offer.id}" type="number" min="1" max="${Math.min(99, offer.remaining)}" value="1" ${closed ? "disabled" : ""}>
        <button class="secondary" data-add="${offer.id}" ${closed ? "disabled" : ""}>${closed ? (offer.remaining ? "已截止" : "已售罄") : "加入"}</button>
      </div>
    </li>`;
  };
  const menus = [...groups].map(([id, offers]) => `<section class="stall-menu">
    <h2>${esc(stalls.get(id))}<small>自取 · 按预约时段备餐</small></h2><ul>${offers.map(row).join("")}</ul>
  </section>`).join("");
  return `<div class="discovery-heading"><div><small>校园食堂 · 预约自取</small><h1>餐品预订</h1></div><span>档口自取 · 每 15 分钟一个取餐时段</span></div>
    <div class="canteen-entrances" aria-label="选择食堂">${canteens.map(name => `<button class="secondary" data-canteen="${esc(name)}" aria-pressed="${state.canteen === name}"><strong>${esc(name)}</strong><small>${name === "小时代食堂" ? "1楼 · 小食 / 奶茶 / 甜品 / 主食" : "1楼、2楼 · 饭菜 / 面点 / 小食 / 茶饮"}</small></button>`).join("")}</div>
    <div class="quick-food"><button class="secondary" data-discover="小食">小食炸物</button><button class="secondary" data-discover="茶饮">奶茶果茶</button><button class="secondary" data-discover="甜品">甜品烘焙</button><button class="secondary" data-discover="">全部餐品</button></div>
    <div class="section-heading" id="menu-start"><h2>${state.stall ? esc(stalls.get(Number(state.stall)) || "档口菜单") : "供应菜单"}</h2><span>不同档口分别下单</span></div>
    <div class="columns menu-columns"><section>
    <form data-form="search" class="menu-search"><input name="search" aria-label="搜索餐品或档口" placeholder="搜索餐品或档口" value="${esc(state.search || "")}"><button>搜索</button></form>
    <div class="toolbar menu-filters">
      <label>食堂<select id="filter-canteen">${option("", "全部食堂", state.canteen)}${canteens.map(name => option(name,name,state.canteen)).join("")}</select></label>
      <label>楼层<select id="filter-floor">${option("", "全部楼层", state.floor)}${floors.map(floor => option(floor,floor+"楼",state.floor)).join("")}</select></label>
      <label>餐次<select id="filter-meal">${meals.map(meal => option(meal,meal,state.meal)).join("")}</select></label>
      <label>窗口<select id="filter-stall">${option("", "全部档口", state.stall)}${[...stalls].map(([id, name]) => option(id, name, state.stall)).join("")}</select></label>
      <label>日期<select id="filter-date">${dates.map(date => option(date, date, state.date)).join("")}</select></label>
    </div>
    <div class="menu-options"><label class="availability-check"><input id="filter-available" type="checkbox" ${state.availableOnly ? "checked" : ""}>仅看可预订</label><label>排序<select id="filter-sort">${option("", "默认顺序", state.sort)}${option("price-up", "价格从低到高", state.sort)}${option("price-down", "价格从高到低", state.sort)}</select></label></div>
    <div class="category-tabs">${["", "米饭", "面点", "汤羹", "小食", "茶饮", "甜品"].map(category => `<button class="secondary" data-category="${category}" aria-pressed="${(state.category || "") === category}">${category || "全部餐品"}</button>`).join("")}<span>找到 ${visible.length} 款餐品</span></div>
    <div class="stack">${menus || empty("没有找到符合条件的餐品，请调整日期、分类或搜索词。")}</div>
    </section><dialog id="cart-drawer" aria-labelledby="cart-drawer-title"><div class="drawer-toolbar"><div><small>预约自取</small><h2 id="cart-drawer-title">确认你的这一餐</h2></div><button class="drawer-close" data-cart-close aria-label="关闭购物车">×</button></div><div id="cart" class="panel"></div><p class="drawer-help">预订后，在“我的订单”查看取餐码与备餐进度。</p></dialog></div>
    `;
}

function cartView() {
  saveCart();
  document.querySelector("#bottom-cart")?.remove();
  const count = [...state.cart.values()].reduce((sum, quantity) => sum + quantity, 0);
  const sum = [...state.cart].reduce((sum, [id, quantity]) => sum + (state.offers.find(offer => offer.id === id)?.price || 0) * quantity, 0);
  const bar = document.createElement("div");
  bar.id = "bottom-cart";
  bar.innerHTML = `<button data-cart-open><span class="cart-bar-count">${count}</span><span class="cart-bar-label">我的购物车<small>${count ? "已选 " + count + " 份餐品" : "选好餐品，预约自取"}</small></span><strong>${money(sum)}</strong><span class="cart-bar-go">查看购物车 ↑</span></button>`;
  app.append(bar);
  const cart = document.querySelector("#cart");
  if (!cart) return;
  const items = [...state.cart].map(([id, quantity]) => [state.offers.find(offer => offer.id === id), quantity])
    .filter(([offer]) => offer);
  if (!items.length) {
    cart.innerHTML = '<div class="cart-heading"><h2>我的购物车</h2><span>0 份</span></div><div class="empty-cart"><span aria-hidden="true">♧</span><p>把喜欢的美味装进来</p><small>选择餐品与口味，预约你的下一餐。</small></div><div class="cart-empty-footer">到店自取 · 按预约时段取餐</div>';
    return;
  }
  const first = Math.max(...items.map(([offer]) => Date.parse(offer.pickup_from)));
  const last = Math.min(...items.map(([offer]) => Date.parse(offer.pickup_to)));
  const slots = [];
  for (let start = first; start + slotMs <= last; start += slotMs) {
    if (start > Date.now()) {
      slots.push(option(localStamp(new Date(start)),
        windowText(localStamp(new Date(start)), localStamp(new Date(start + slotMs))), state.pickup));
    }
  }
  const total = items.reduce((sum, [offer, quantity]) => sum + offer.price * quantity, 0);
  cart.innerHTML = `<div class="cart-heading"><h2>我的购物车</h2><span>${count} 份</span></div><div class="cart-store"><span class="cart-pickup-badge">到店自取</span><p>${esc(items[0][0].stall_name)}</p></div>
    <div class="cart-products">${items.map(([offer, quantity]) => `<article class="cart-product"><div class="cart-product-main"><img src="/assets/${foodPhoto(offer.name)}.jpg" alt="${esc(offer.name)}">
      <div class="cart-product-name"><strong>${esc(offer.name)}</strong><small>单价 ${money(offer.price)}</small><b>${money(offer.price * quantity)}</b></div><div class="quantity-stepper"><button class="secondary" data-adjust="${offer.id}" data-delta="-1" aria-label="减少${esc(offer.name)}">−</button><span>${quantity}</span><button class="secondary" data-adjust="${offer.id}" data-delta="1" aria-label="增加${esc(offer.name)}">＋</button></div><button class="cart-remove" data-remove="${offer.id}" aria-label="移除${esc(offer.name)}">移除</button>
      </div><details class="cart-customize"><summary>口味与备注 <span>${esc((offer.customization === "drink" ? [state.preferences[offer.id]?.sweetness || "标准糖度", state.preferences[offer.id]?.ice || "标准冰量"] : offer.customization === "savory" ? [state.preferences[offer.id]?.spice || "标准辣度", state.preferences[offer.id]?.flavor || "标准口味"] : ["可填写备注"]).join(" · "))}${state.preferences[offer.id]?.note ? " · 有备注" : ""}</span></summary><div class="cart-preferences">${offer.customization === "drink" ? `<label>糖度<select data-pref="sweetness" data-id="${offer.id}">${["标准","无糖","三分糖","五分糖","七分糖","全糖"].map(value => option(value,value,state.preferences[offer.id]?.sweetness || "标准")).join("")}</select></label><label>冰量<select data-pref="ice" data-id="${offer.id}">${["标准","正常冰","少冰","去冰","常温","热饮"].map(value => option(value,value,state.preferences[offer.id]?.ice || "标准")).join("")}</select></label>` : offer.customization === "savory" ? `<label>辣度<select data-pref="spice" data-id="${offer.id}">${["标准","不辣","微辣","中辣","重辣"].map(value => option(value,value,state.preferences[offer.id]?.spice || "标准")).join("")}</select></label><label>口味<select data-pref="flavor" data-id="${offer.id}">${["标准","清淡","少盐","少油"].map(value => option(value,value,state.preferences[offer.id]?.flavor || "标准")).join("")}</select></label>` : "" }<label class="cart-note">备注<input data-pref="note" data-id="${offer.id}" maxlength="200" placeholder="如不放葱，请与档口确认能否满足" value="${esc(state.preferences[offer.id]?.note || "")}"></label></div></details></article>`).join("")}</div>
    <div class="between cart-total"><span>餐品合计<small>共 ${count} 份 · 到店自取</small></span><strong class="price">${money(total)}</strong></div>
    ${slots.length ? `<form data-form="order"><label>取餐时段<select name="pickup_start">${slots.join("")}</select></label>
      <button class="cart-checkout">提交预订 <span>${money(total)} →</span></button><small>提交成功后模拟扣款，请确认档口与取餐时间。</small></form>` : "<p>所选餐品没有共同的取餐时段。</p>"}`;
}

function orderButton(order, action, label, style = "secondary") {
  return `<button class="${style}" data-order="${order.id}" data-action="${action}">${label}</button>`;
}

function orderDetails(order) {
  if (state.user.role === "student") {
    const grades = [5, 4, 3, 2, 1].map(value => option(value, value + " 分")).join("");
    const evaluation = order.food ? `<p>餐品 ${order.food} 分 · 服务 ${order.service} 分 · ${esc(order.comment)}</p>` : "";
    return `
      ${["pending", "accepted", "preparing", "ready"].includes(order.status) ? `<p>取餐码 <span class="code">${esc(order.code)}</span></p>` : ""}
      <div class="actions">
        ${order.can_cancel ? orderButton(order, "cancel", "取消预订", "danger") : ""}
        ${order.status === "completed" && !order.received ? orderButton(order, "receive", "确认已取餐") : ""}
      </div>
      ${evaluation}
      ${order.status === "completed" && order.received && !order.food ? `<details><summary>提交评价</summary>
        <form data-form="review" data-id="${order.id}">
          <div class="toolbar"><label>餐品评分<select name="food">${grades}</select></label>
          <label>服务评分<select name="service">${grades}</select></label></div>
          <label>评价<textarea name="comment" required maxlength="300"></textarea></label><button>提交评价</button>
        </form></details>` : ""}
      <details><summary>反馈投诉</summary><form data-form="complaint" data-id="${order.id}">
        <label>说明<textarea name="content" required maxlength="500"></textarea></label><button>提交投诉</button>
      </form></details>`;
  }
  const next = {pending: ["accept", "接单"], accepted: ["prepare", "开始备餐"], preparing: ["ready", "标记待取餐"]};
  return `
    <div class="actions">
      ${next[order.status] && !order.can_expire ? orderButton(order, ...next[order.status]) : ""}
      ${order.can_expire ? orderButton(order, "expire", "登记超时未取", "danger") : ""}
    </div>
    ${order.status === "ready" && !order.can_expire ? `<form data-form="verify" data-id="${order.id}">
      <label>学生出示的取餐码<input name="code" minlength="8" maxlength="8" required autocomplete="off"></label>
      <button>核验并完成</button></form>` : ""}
    ${!["completed", "cancelled", "expired"].includes(order.status) ? `<details><summary>异常取消</summary>
      <form data-form="reject" data-id="${order.id}"><label>原因<input name="reason" placeholder="例如：餐品临时缺货" required maxlength="160"></label>
      <button class="danger">取消并恢复余量</button></form></details>` : ""}
    ${order.food ? `<p>餐品 ${order.food} 分 · 服务 ${order.service} 分 · ${esc(order.comment)}</p>` : ""}`;
}

function accountView(orders) {
  const active = orders.filter(order => ["pending","accepted","preparing","ready"].includes(order.status));
  const ready = orders.filter(order => order.status === "ready");
  const completed = orders.filter(order => order.status === "completed");
  const favorites = state.community?.favorites || [];
  return `<div class="account-page"><section class="account-profile"><div class="account-avatar" aria-hidden="true">${esc(state.user.name.slice(0,1))}</div><div><h2>${esc(state.user.name)}</h2><p>学生账号 · 校园食堂餐品预订</p></div><button class="secondary" data-logout>退出登录</button></section>
    <section class="panel"><div class="between"><h3>我的订餐</h3><button class="secondary" data-tab="orders">全部订单 →</button></div><div class="account-stats"><button data-account-orders="active"><strong>${active.length}</strong><span>进行中</span></button><button data-account-orders="ready"><strong>${ready.length}</strong><span>待取餐</span></button><button data-account-orders="completed"><strong>${completed.length}</strong><span>已完成</span></button></div></section>
    <section class="account-services"><button data-tab="favorites"><span class="account-service-icon" aria-hidden="true">♡</span><strong>我的收藏</strong><small>${favorites.length} 项收藏 · 查看喜欢的餐品与档口</small><span aria-hidden="true">→</span></button><button data-tab="stalls"><span class="account-service-icon" aria-hidden="true">⌂</span><strong>档口与评价</strong><small>查看档口信息、取餐说明和评价</small><span aria-hidden="true">→</span></button><button data-tab="complaints"><span class="account-service-icon" aria-hidden="true">✉</span><strong>投诉与反馈</strong><small>提交问题，查看处理进度与回复</small><span aria-hidden="true">→</span></button></section>
    <p class="muted account-tip">餐品制作及取餐进度可在“我的订单”中查看，请按预约时段到对应档口取餐。</p></div>`;
}

function ordersView(orders) {
  const selected = state.orderStatus || "";
  const visible = orders.filter(order => !selected || (selected === "active" ? ["pending","accepted","preparing","ready"].includes(order.status) : order.status === selected));
  return `<div class="between"><h2>${state.user.role === "student" ? "我的订单" : "档口订单"}</h2>
      <button class="secondary" data-refresh>刷新订单</button></div>
    <div class="order-filters" aria-label="订单状态">
      ${[["", "全部"], ["active", "进行中"], ...Object.entries(states)].map(([status, label]) =>
        `<button class="secondary" data-status="${status}" aria-pressed="${selected === status}">${label} <span>${orders.filter(order => !status || (status === "active" ? ["pending","accepted","preparing","ready"].includes(order.status) : order.status === status)).length}</span></button>`).join("")}
    </div>
    <div class="stack">${visible.map(order => `<article class="card stack">
      <div class="between"><h3>订单 #${order.id} · ${esc(state.user.role === "student" ? order.stall_name : order.student_name)}</h3>
        <span class="badge status-${order.status}">${states[order.status]}</span></div>
      <small>下单时间 ${esc(time(order.created_at))}</small>
      <p class="muted">取餐时段 ${windowText(order.pickup_start, order.pickup_end)} · ${order.payment === "paid" ? "模拟已支付" : "模拟已退款"}</p>
      <ul class="items">${order.items.map(item => `<li>${esc(item.name)} × ${item.quantity} · ${money(item.price * item.quantity)}<small class="order-item-options">${esc(item.spice || "标准")} / ${esc(item.flavor || "标准")}${item.sweetness && item.sweetness !== "标准" ? " · " + esc(item.sweetness) : ""}${item.ice && item.ice !== "标准" ? " · " + esc(item.ice) : ""}${item.note ? " · 备注 " + esc(item.note) : ""}</small></li>`).join("")}</ul>
      <p>合计 <strong>${money(order.total)}</strong> ${order.reason ? "· " + esc(order.reason) : ""}</p>
      <ol class="order-progress">${["pending","accepted","preparing","ready","completed"].map((status,index) => {
        const current = ["pending","accepted","preparing","ready","completed"].indexOf(order.status);
        return `<li class="${index <= current ? "reached" : ""}" ${index === current ? 'aria-current="step"' : ""}>${states[status]}</li>`;
      }).join("")}</ol>
      ${orderDetails(order)}
    </article>`).join("") || empty("暂无订单。")}</div>`;
}

function offersView(offers) {
  const day = localStamp(new Date(Date.now() + 86400000)).slice(0, 10);
  return `<div class="columns"><section><h2>已发布餐品</h2><div class="stack">${offers.map(offer => `
    <article class="card stack">
      <div class="between"><h3>${esc(offer.name)}</h3><span class="badge">${offer.active ? "供应中" : "已暂停"}</span></div>
      <p>${money(offer.price)} · 剩余 ${offer.remaining} / ${offer.quantity} 份</p>
      <p class="muted">${windowText(offer.pickup_from, offer.pickup_to)} · 截止 ${time(offer.cutoff)}</p>
      <button class="secondary" data-toggle="${offer.id}">${offer.active ? "暂停供应" : "恢复供应"}</button>
      <details><summary>调整供应总量</summary><form data-form="quantity" data-id="${offer.id}">
        <label>新总量<input name="quantity" type="number" min="0" max="10000" value="${offer.quantity}" required></label>
        <button>更新总量</button></form></details>
    </article>`).join("") || empty("暂无供应记录。")}</div></section>
    <section class="panel"><h2>发布餐品</h2><form data-form="publish">
      <label>餐品名称<input name="name" required maxlength="60"></label>
      <label>单价（元）<input name="price" type="number" min=".01" max="1000" step=".01" required></label>
      <label>供应总量<input name="quantity" type="number" min="1" max="10000" required></label>
      <label>预订截止<input name="cutoff" type="datetime-local" value="${day}T10:30" required></label>
      <label>取餐开始<input name="pickup_from" type="datetime-local" value="${day}T11:30" required></label>
      <label>取餐结束<input name="pickup_to" type="datetime-local" value="${day}T13:00" required></label>
      <small>取餐时段每 15 分钟一档。</small><button>发布餐品</button>
    </form></section></div>`;
}

function table(headers, values) {
  if (!values.length) return empty("暂无数据。");
  return `<div class="panel table-wrap"><table><thead><tr>${headers.map(header => `<th scope="col">${header}</th>`).join("")}</tr></thead>
    <tbody>${values.map(row => `<tr>${row.map(value => `<td>${esc(value)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function statsView({summary, dishes, slots}) {
  const metrics = [["累计预订订单", summary.orders], ["预订餐品份数", summary.portions],
    ["已完成订单", summary.completed], ["完成订单金额（模拟）", money(summary.sales)]];
  return `<div class="grid">${metrics.map(([label, value]) => `<div class="card"><small>${label}</small><div class="stat">${value}</div></div>`).join("")}</div>
    <h2>餐品预订量</h2><p class="muted">累计预订量包含取消和超时记录，完成量只统计已核验订单。</p>
    ${table(["档口", "餐品", "预订份数", "完成份数"], dishes.map(dish => [dish.stall, dish.name, dish.ordered, dish.completed]))}
    <h2>预约取餐时段分布</h2>${table(["取餐开始时间（跨日汇总）", "预订订单数"], slots.map(slot => [slot.slot, slot.orders]))}`;
}

function activeSelect(active) {
  return `<label>状态<select name="active">${option(1, "启用", active)}${option(0, "停用", active)}</select></label>`;
}

function canteenField(selected = "一食堂", key = "canteen") {
  return `<label>${key === "canteen" ? "所属食堂" : "负责人范围"}<select name="${key}">${(key === "managed_canteen" ? ["", "一食堂", "二食堂", "小时代食堂"] : ["一食堂", "二食堂", "小时代食堂"]).map(name => option(name,name || "仅绑定窗口",selected)).join("")}</select></label>`;
}
function floorField(selected = 1) {
  return `<label>楼层<select name="floor">${[1,2].map(floor => option(floor,floor+"楼",selected)).join("")}</select></label>`;
}

function stallsView(stalls) {
  return `<div class="columns"><section class="stack"><h2>档口列表</h2>${stalls.map(stall => `<div class="panel">
    <form data-form="stall" data-id="${stall.id}"><label>档口名称<input name="name" value="${esc(stall.name)}" maxlength="80" required></label>
    ${canteenField(stall.canteen)}${floorField(stall.floor)}${activeSelect(stall.active)}<button>保存档口</button></form></div>`).join("")}</section>
    <section class="panel"><h2>新增档口</h2><form data-form="stall">
      <label>档口名称<input name="name" maxlength="80" required></label>${canteenField()}${floorField()}<button>新增档口</button>
    </form></section></div>`;
}

function staffView(staff, stalls) {
  const stallSelect = selected => `<label>所属档口<select name="stall_id" required>
    ${stalls.map(stall => option(stall.id, stall.name, selected)).join("")}</select></label>`;
  return `<div class="columns"><section class="stack"><h2>工作人员列表</h2>${staff.map(person => `<div class="panel">
    <p class="muted">登录账号 ${esc(person.username)}</p>
    <form data-form="staff" data-id="${person.id}"><label>显示名称<input name="name" value="${esc(person.name)}" maxlength="80" required></label>
    ${stallSelect(person.stall_id)}${canteenField(person.managed_canteen,"managed_canteen")}${activeSelect(person.active)}<button>保存账号</button></form></div>`).join("")}</section>
    <section class="panel"><h2>新建工作人员账号</h2><form data-form="staff">
      <label>登录账号<input name="username" maxlength="40" required></label>
      <label>显示名称<input name="name" maxlength="80" required></label>
      <label>初始密码<input name="password" type="password" minlength="5" maxlength="100" required></label>
      ${stallSelect()}${canteenField("","managed_canteen")}<button>创建账号</button></form></section></div>`;
}

function complaintsView(complaints, admin) {
  return `<h2>${admin ? "投诉处理" : "我的投诉"}</h2><div class="stack">
    ${complaints.map(item => `<article class="card stack">
      <div class="between"><h3>投诉 #${item.id} · 订单 #${item.order_id}</h3><span class="badge">${item.reply ? "已处理" : "待处理"}</span></div>
      ${admin ? `<p class="muted">提交人 ${esc(item.student_name)}</p>` : ""}
      <p>${esc(item.content)}</p>
      ${item.reply ? `<p>处理回复：${esc(item.reply)}</p>` : ""}
      ${admin && !item.reply ? `<form data-form="reply" data-id="${item.id}">
        <label>处理回复<textarea name="reply" maxlength="500" required></textarea></label><button>回复并结案</button>
      </form>` : ""}
    </article>`).join("") || empty("暂无投诉。")}</div>`;
}

async function render() {
  const user = state.user;
  if (!user) {
    loginView();
    return;
  }
  const tab = state.tab;
  let windows = [];
  if (user.managed_canteen) {
    windows = await api("managed-windows");
    if (!windows.some(window => window.id === Number(state.managedWindow))) state.managedWindow = windows[0]?.id;
  }
  const role = user.role;
  identity.innerHTML = `<span>${esc(user.name)} · ${roles[role]}</span><button class="secondary" data-logout>退出</button>`;
  const title = {
    student: "学生订餐",
    staff: user.stall_name,
    admin: "食堂管理",
  }[role];
  const navButton = ([id,name]) => `<button data-tab="${id}" aria-pressed="${id === tab}">${name}</button>`;
  const nav = Object.entries(tabs[role]).filter(([id]) => role !== "student" || ["home","menu","orders","account"].includes(id)).sort(([a],[b]) => role === "student" ? ["home","menu","orders","account"].indexOf(a) - ["home","menu","orders","account"].indexOf(b) : 0).map(navButton).join("");
  app.innerHTML = `${role === "student" ? "" : `<h1 class="page-title">${esc(title)}</h1>`}
    ${user.managed_canteen ? `<section class="panel manager-window"><strong>${esc(user.managed_canteen)}总负责人</strong><label>当前管理窗口<select id="manager-window">${windows.map(window => option(window.id,window.name,state.managedWindow)).join("")}</select></label></section>` : ""}
    <nav class="workspace-nav" aria-label="功能导航">${nav}</nav>
    <section id="view"><p class="muted">正在加载…</p></section>`;
  document.querySelector(".top-inner > .workspace-nav")?.remove();
  if (role === "student") document.querySelector(".top-inner").insertBefore(app.querySelector(".workspace-nav"), identity);
  const view = app.querySelector("#view");
  let content;
  if (role === "student" && ["home", "menu", "favorites", "stalls", "account"].includes(tab)) {
    state.community = await api("community");
  }
  if (role === "admin") {
    const data = await api("admin");
    const pages = {stats: () => statsView(data.stats), stalls: () => stallsView(data.stalls),
      staff: () => staffView(data.staff, data.stalls), complaints: () => complaintsView(data.complaints, true)};
    content = pages[tab]();
  } else if (tab === "account") {
    content = accountView(await api("orders"));
  } else if (tab === "favorites" || tab === "stalls") {
    content = communityView(tab === "favorites");
  } else if (tab === "menu" || tab === "home") {
    const offers = await api("menu");
    if (!view.isConnected) return;
    state.offers = offers;
    const ids = new Set(offers.filter(offer => offer.remaining >= (state.cart.get(offer.id) || 1) && new Date(offer.cutoff) > new Date()).map(offer => offer.id));
    for (const id of state.cart.keys()) {
      if (!ids.has(id)) state.cart.delete(id);
    }
    content = tab === "home" ? homeView() : menuView();
  } else if (tab === "orders") {
    content = ordersView(await api("orders"));
  } else if (tab === "profile") {
    const profile = await api("stall-profile");
    content = `<section class="panel"><h2>档口资料</h2><form data-form="profile">
      <label>档口位置<input name="location" maxlength="500" value="${esc(profile.location)}" placeholder="食堂、楼层及窗口号"></label>
      <label>营业时间<input name="hours" maxlength="500" value="${esc(profile.hours)}"></label>
      <label>取餐说明<textarea name="instructions" maxlength="500">${esc(profile.instructions)}</textarea></label><button>保存资料</button></form></section>`;
  } else if (tab === "offers") {
    content = offersView(await api("offers"));
  } else {
    content = complaintsView(await api("complaints"), false);
  }
  if (!view.isConnected) return;
  view.innerHTML = content;
  if (tab === "menu") cartView();
}

async function signIn() {
  state.user = await api("session");
  state.tab = state.user.role === "student" ? "home" : Object.keys(tabs[state.user.role])[0];
  state.cart.clear();
  state.preferences = {};
  state.pickup = "";
  try {
    const saved = JSON.parse(localStorage.getItem("canteen-cart-" + state.user.id) || "{}");
    if (Array.isArray(saved.items)) {
      for (const [id, quantity] of saved.items) {
        if (Number.isInteger(id) && Number.isInteger(quantity) && quantity > 0 && quantity <= 99) state.cart.set(id, quantity);
      }
    }
    state.preferences = saved.preferences && typeof saved.preferences === "object" ? saved.preferences : {};
    state.pendingOrder = saved.pendingOrder;
    if (typeof saved.pickup === "string") state.pickup = saved.pickup;
  } catch { state.cart.clear(); }
  state.stall = "";
  state.canteen = "";
  state.floor = "";
  state.date = "";
  state.search = "";
  state.category = "";
  state.orderStatus = "";
  await render();
}

function addItem(id) {
  const offer = state.offers.find(item => item.id === id);
  const input = document.querySelector("#qty-" + id);
  if (!input.reportValidity()) return;
  const existing = state.offers.find(item => state.cart.has(item.id));
  if (existing && existing.stall_id !== offer.stall_id) {
    throw new Error("不同档口请分别下单，请先提交或清空当前预订。");
  }
  if (existing && (existing.pickup_from.slice(0,10) !== offer.pickup_from.slice(0,10) || mealName(existing) !== mealName(offer))) {
    throw new Error("餐袋中已有其他日期或餐次的餐品，请先提交或移除。");
  }
  const total = (state.cart.get(id) || 0) + input.valueAsNumber;
  if (total > Math.min(99, offer.remaining)) throw new Error("所选数量超过余量或单品上限。");
  state.cart.set(id, total);
  cartView();
  notify("已加入预订");
}

async function handleError(error) {
  if (error.network) {
    document.querySelector(".top-inner > .workspace-nav")?.remove();
  if (role === "student") document.querySelector(".top-inner").insertBefore(app.querySelector(".workspace-nav"), identity);
  const view = app.querySelector("#view");
    if (view) view.innerHTML = `<section class="panel"><h2>暂时无法连接服务器</h2><p>${esc(error.message)}</p><button data-refresh>重试加载</button></section>`;
  }
  if (error.status === 401 && state.user) {
    state.user = null;
    loginView();
  }
  notify(error.message, true);
}

document.addEventListener("click", event => {
  const drawer = document.querySelector("#cart-drawer");
  if (event.target !== drawer) return;
  const rect = drawer.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) drawer.close();
});

document.addEventListener("click", async event => {
  const button = event.target.closest("button");
  if (!button || button.disabled) return;
  const {demo, tab, add, remove, order, action, toggle, logout} = button.dataset;
  try {
    if ("accountOrders" in button.dataset) {
      state.orderStatus = button.dataset.accountOrders;
      state.tab = "orders";
      await render();
    } else if ("homeOffer" in button.dataset || "homeCanteen" in button.dataset || "homeCategory" in button.dataset) {
      const offer = state.offers.find(item => item.id === Number(button.dataset.homeOffer));
      state.canteen = offer?.canteen || button.dataset.homeCanteen || "";
      state.stall = offer ? String(offer.stall_id) : "";
      state.category = button.dataset.homeCategory || "";
      state.search = offer?.name || "";
      state.floor = "";
      state.date = offer ? offer.pickup_from.slice(0,10) : "";
      state.tab = "menu";
      await render();
    } else if ("canteen" in button.dataset || "discover" in button.dataset) {
      if ("canteen" in button.dataset) { state.canteen = button.dataset.canteen; state.category = ""; }
      else state.category = button.dataset.discover;
      state.floor = "";
      state.stall = "";
      state.search = "";
      const relevant = state.offers.filter(offer => (!state.canteen || offer.canteen === state.canteen) && (!state.category || foodCategory(offer.name) === state.category));
      const next = relevant.find(offer => offer.remaining > 0 && new Date(offer.cutoff) > new Date()) || relevant[0];
      if (next) { state.date = next.pickup_from.slice(0,10); state.meal = mealName(next); }
      app.querySelector("#view").innerHTML = menuView();
      cartView();
    } else if ("auth" in button.dataset) {
      loginView(button.dataset.auth === "register");
    } else if ("cartOpen" in button.dataset) {
      document.querySelector("#cart-drawer")?.showModal();
    } else if ("cartClose" in button.dataset) {
      document.querySelector("#cart-drawer")?.close();
      document.querySelector("[data-cart-open]")?.focus();
    } else if ("favorite" in button.dataset) {
      const stall = Number(button.dataset.favorite);
      const name = button.dataset.dish;
      button.disabled = true;
      try {
        await api("favorite", {stall_id:stall,dish_name:name,saved:isFavorite(stall,name) ? 0 : 1});
        await render();
      } finally { button.disabled = false; }
    } else if ("openMenu" in button.dataset) {
      state.stall = button.dataset.openMenu;
      state.tab = "menu";
      state.search = "";
      state.category = "";
      await render();
    } else if ("category" in button.dataset) {
      state.category = button.dataset.category;
      app.querySelector("#view").innerHTML = menuView();
      cartView();
      document.querySelector("#menu-start").scrollIntoView({behavior: "smooth"});
    } else if ("stall" in button.dataset) {
      state.stall = button.dataset.stall;
      state.category = "";
      app.querySelector("#view").innerHTML = menuView();
      cartView();
      document.querySelector("#menu-start").scrollIntoView({behavior: "smooth"});
    } else if ("adjust" in button.dataset) {
      const id = Number(button.dataset.adjust);
      const quantity = (state.cart.get(id) || 0) + Number(button.dataset.delta);
      const offer = state.offers.find(item => item.id === id);
      if (quantity > Math.min(99, offer.remaining)) throw new Error("已达到可预订数量");
      if (quantity <= 0) state.cart.delete(id);
      else state.cart.set(id, quantity);
      cartView();
    } else if ("status" in button.dataset) {
      state.orderStatus = button.dataset.status;
      await render();
    } else if ("refresh" in button.dataset) {
      button.disabled = true;
      await render();
    } else if (demo) {
      const form = app.querySelector("form");
      form.elements.username.value = demo;
      form.elements.password.value = "12345";
      form.elements.username.focus();
    } else if (tab) {
      state.tab = tab;
      await render();
    } else if (add) {
      addItem(Number(add));
    } else if (remove) {
      state.cart.delete(Number(remove));
      cartView();
    } else if (logout !== undefined) {
      button.disabled = true;
      await api("logout", {});
      state.user = null;
      loginView();
    } else if (order || toggle) {
      if (action === "cancel" && !window.confirm("确定取消这笔预订？")) return;
      button.disabled = true;
      if (order) await api("order-action", {id: Number(order), action});
      if (toggle) await api("offer-action", {id: Number(toggle), action: "toggle"});
      notify("操作已完成");
      await render();
    }
  } catch (error) {
    await handleError(error);
  } finally {
    button.disabled = false;
  }
});

app.addEventListener("input", event => {
  const key = event.target.dataset.pref;
  if (!key) return;
  const id = event.target.dataset.id;
  state.preferences[id] = {...state.preferences[id], [key]:event.target.value};
  saveCart();
});

app.addEventListener("change", async event => {
  if (event.target.id === "manager-window") {
    state.managedWindow = Number(event.target.value);
    try { await render(); } catch(error) { await handleError(error); }
    return;
  }
  if (event.target.name === "pickup_start") {
    state.pickup = event.target.value;
    saveCart();
    return;
  }
  if (event.target.id === "filter-canteen") {
    state.canteen = event.target.value;
    state.floor = "";
    state.stall = "";
    state.category = "";
    state.search = "";
    const next = state.offers.find(offer => (!state.canteen || offer.canteen === state.canteen) && offer.remaining > 0 && new Date(offer.cutoff) > new Date());
    if (next) { state.date = next.pickup_from.slice(0,10); state.meal = mealName(next); }
  }
  else if (event.target.id === "filter-floor") { state.floor = event.target.value; state.stall = ""; }
  else if (event.target.id === "filter-meal") state.meal = event.target.value;
  else if (event.target.id === "filter-stall") state.stall = event.target.value;
  else if (event.target.id === "filter-date") state.date = event.target.value;
  else if (event.target.id === "filter-available") state.availableOnly = event.target.checked;
  else if (event.target.id === "filter-sort") state.sort = event.target.value;
  else return;
  app.querySelector("#view").innerHTML = menuView();
  cartView();
});

app.addEventListener("submit", async event => {
  const form = event.target;
  event.preventDefault();
  const kind = form.dataset.form;
  const id = Number(form.dataset.id);
  const data = Object.fromEntries(new FormData(form));
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = true;
  try {
    if (kind === "search") {
      state.search = data.search.trim();
      app.querySelector("#view").innerHTML = menuView();
      cartView();
      return;
    }
    if (kind === "login" || kind === "register") {
      if (kind === "register" && data.password !== data.confirm_password) throw new Error("两次密码不一致");
      await api(kind, data);
      await signIn();
      return;
    }
    if (kind === "order") {
      const lines = [...state.cart].map(([id, quantity]) => {
        const offer = state.offers.find(item => item.id === id);
        return {offer, quantity};
      });
      const total = lines.reduce((sum, item) => sum + item.offer.price * item.quantity, 0);
      const summary = [lines[0].offer.stall_name, "取餐时间 " + time(data.pickup_start),
        ...lines.map(item => item.offer.name + " × " + item.quantity + " / " + (state.preferences[item.offer.id]?.spice || "标准") + " / " + (state.preferences[item.offer.id]?.flavor || "标准") + " / " + (state.preferences[item.offer.id]?.sweetness || "标准糖度") + " / " + (state.preferences[item.offer.id]?.ice || "标准温度") + " " + (state.preferences[item.offer.id]?.note || "")), "合计 " + money(total), "确认提交并模拟支付？"].join("\n");
      if (!window.confirm(summary)) return;
      data.items = [...state.cart].map(([offer_id, quantity]) => ({offer_id, quantity, ...state.preferences[offer_id]}));
      const fingerprint = JSON.stringify(data);
      if (state.pendingOrder?.fingerprint !== fingerprint) state.pendingOrder = {fingerprint, request_id:crypto.randomUUID()};
      data.request_id = state.pendingOrder.request_id;
      saveCart();
      const order = await api("orders", data);
      state.pendingOrder = null;
      state.cart.clear();
      state.pickup = "";
      saveCart();
      state.tab = "orders";
      state.orderStatus = "";
      notify("预订成功，订单号 #" + order.id);
    } else {
      const endpoints = {
        profile: "stall-profile", review: "order-action", verify: "order-action", reject: "order-action",
        complaint: "complaints", reply: "admin/complaint", publish: "offers",
        quantity: "offer-action", stall: "admin/stall", staff: "admin/staff",
      };
      for (const key of ["quantity", "stall_id", "active", "food", "service", "floor"]) {
        if (key in data) data[key] = Number(data[key]);
      }
      if (kind === "publish") data.price = Math.round(Number(data.price) * 100);
      if (id) data.id = id;
      if (kind === "complaint") data.order_id = id;
      if (["review", "verify", "reject", "quantity"].includes(kind)) data.action = kind;
      await api(endpoints[kind], data);
      notify("操作已完成");
    }
    await render();
  } catch (error) {
    await handleError(error);
  } finally {
    button.disabled = false;
  }
});

signIn().catch(error => {
  loginView();
  if (error.status !== 401) notify(error.message, true);
});

let observedOrders = new Map();
let observedUser;
let polling = false;
setInterval(async () => {
  if (polling || !state.user || state.user.role !== "student" || document.hidden) return;
  polling = true;
  const userId = state.user.id;
  try {
    const orders = await api("orders");
    if (state.user?.id !== userId) return;
    if (observedUser !== userId) { observedOrders = new Map(); observedUser = userId; }
    const changed = orders.filter(order => observedOrders.has(order.id) && observedOrders.get(order.id) !== order.status);
    observedOrders = new Map(orders.map(order => [order.id,order.status]));
    if (changed.length) {
      notify(changed.map(order => "订单 #" + order.id + " " + states[order.status]).join("；"));
      if (state.tab === "orders" && !document.querySelector("form :focus")) await render();
    }
  } catch { /* 网络恢复后下轮继续检查。 */ }
  finally { polling = false; }
}, 10000);
