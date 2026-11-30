const { createApp, ref, reactive, computed, onMounted, onUnmounted } = Vue;


const API = '/api/v1';
const TOKEN_KEY = 'fd_token';

createApp({
  setup() {
    /* ---------- состояние ---------- */
    const token = ref(localStorage.getItem(TOKEN_KEY));
    const user = ref(null);
    const tab = ref('catalog');
    const authMode = ref('login');
    const busy = ref(false);
    const loading = reactive({ catalog: false, cart: false, orders: false, sellerOrders: false });

    const categories = ref([]);
    const products = ref([]);
    const selectedCategory = ref(null);
    const productNames = reactive({});
    const sellerProducts = ref([]);
    const editingProductId = ref(null);

    const cart = ref({ items: [], total: 0, items_count: 0 });
    const orders = ref([]);
    const sellerOrders = ref([]);

    const loginForm = reactive({ email: '', password: '' });
    const regForm = reactive({ username: '', email: '', full_name: '', password: '', role: 'buyer' });
    const profileForm = reactive({ full_name: '', email: '' });
    const passwordForm = reactive({ old_password: '', new_password: '' });
    const catForm = reactive({ name: '', slug: '' });
    const catSlugTouched = ref(false);
    const prodForm = reactive({ name: '', description: '', price: null, category_id: '', image_url: '' });

    const toast = reactive({ text: '', type: 'ok' });
    let toastTimer = null;

    const inspector = reactive({
      open: true, pending: false, method: '', url: '',
      status: null, requestBody: null, responseBody: null,
    });

    /* ---------- вычисляемые ---------- */
    const isSeller = computed(() => user.value?.role === 'seller');

    const tabs = computed(() => {
      const list = [{ id: 'catalog', label: 'Каталог' }];
      if (!user.value) return [...list, { id: 'auth', label: 'Вход / Регистрация' }];
      if (isSeller.value) list.push({ id: 'seller', label: 'Панель продавца' });
      list.push(
        { id: 'cart', label: 'Корзина' },
        { id: 'orders', label: 'Мои заказы' },
        { id: 'profile', label: 'Профиль' },
      );
      return list;
    });

    const inspectorStatusClass = computed(() => {
      const s = inspector.status;
      if (inspector.pending) return 'bg-white/10';
      if (typeof s !== 'number') return 'bg-red-500 text-white';
      if (s < 300) return 'bg-emerald-500 text-ink';
      if (s < 400) return 'bg-sky-400 text-ink';
      if (s < 500) return 'bg-amber-400 text-ink';
      return 'bg-red-500 text-white';
    });

    /* ---------- утилиты ---------- */
    function notify(text, type = 'ok') {
      toast.text = text;
      toast.type = type;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => (toast.text = ''), 4000);
    }

    const moneyFmt = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' });
    const money = (v) => moneyFmt.format(Number(v) || 0);
    const dateTime = (v) => (v ? new Date(v).toLocaleString('ru-RU') : '');

    const ORDER_STATUSES = ['Unpaid', 'Paid', 'Processing', 'Shipped', 'Delivered', 'Cancelled'];
    const CANCELLABLE = ['Unpaid', 'Paid', 'Processing'];
    const canCancel = (o) => CANCELLABLE.includes(o.status);
    const STATUS_CLASSES = {
      Unpaid: 'bg-amber-100 text-amber-800',
      Paid: 'bg-emerald-100 text-emerald-800',
      Processing: 'bg-sky-100 text-sky-800',
      Shipped: 'bg-indigo-100 text-indigo-800',
      Delivered: 'bg-green-200 text-green-900',
      Cancelled: 'bg-red-100 text-red-800',
    };
    const statusClass = (s) => STATUS_CLASSES[s] || 'bg-slate-100 text-slate-700';
    const formatTimer = (sec) => {
      const s = Math.max(0, Number(sec) || 0);
      const mins = String(Math.floor(s / 60)).padStart(2, '0');
      const secs = String(s % 60).padStart(2, '0');
      return `${mins}:${secs}`;
    };

    const VENDOR_STATUS_LABELS = {
      Pending: 'Ожидает',
      Confirmed: 'Подтверждён',
      Rejected: 'Отклонён',
    };
    const VENDOR_STATUS_CLASSES = {
      Pending: 'bg-amber-100 text-amber-800',
      Confirmed: 'bg-emerald-100 text-emerald-800',
      Rejected: 'bg-red-100 text-red-800',
    };
    const vendorStatusLabel = (s) => VENDOR_STATUS_LABELS[s] || s || 'Ожидает';
    const vendorStatusClass = (s) => VENDOR_STATUS_CLASSES[s] || 'bg-slate-100 text-slate-700';


    function errorText(data, status) {
      const d = data && data.detail;
      if (typeof d === 'string') return d;
      if (Array.isArray(d)) return d.map((e) => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`).join('; ');
      return `Ошибка ${status}`;
    }

    const slugify = (s) => s.toLowerCase().trim()
      .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

    /* ---------- HTTP-клиент + инспектор ---------- */
    async function api(method, path, { body, auth = true, quiet = false } = {}) {
      const url = API + path;
      const headers = {};
      if (body !== undefined) headers['Content-Type'] = 'application/json';
      if (auth && token.value) headers['Authorization'] = `Bearer ${token.value}`;

      const shown = body && typeof body === 'object' ? { ...body } : body;
      if (shown && shown.password) shown.password = '••••••••';
      if (shown && shown.old_password) shown.old_password = '••••••••';
      if (shown && shown.new_password) shown.new_password = '••••••••';

      if (!quiet) Object.assign(inspector, {
        pending: true, method, url, status: null,
        requestBody: shown !== undefined ? JSON.stringify(shown, null, 2) : null,
        responseBody: null,
      });

      let res;
      try {
        res = await fetch(url, {
          method, headers,
          body: body !== undefined ? JSON.stringify(body) : undefined,
        });
      } catch (e) {
        if (!quiet) Object.assign(inspector, {
          pending: false, status: 'NETWORK',
          responseBody: `Не удалось выполнить запрос: ${e.message}\nПроверьте, что Nginx проксирует /api/ на бэкенд.`,
        });
        throw new Error('Нет связи с сервером');
      }

      const text = await res.text();
      let data = null;
      try { data = text ? JSON.parse(text) : null; } catch { data = text; }

      if (!quiet) Object.assign(inspector, {
        pending: false, status: res.status,
        responseBody: typeof data === 'string' ? data : JSON.stringify(data, null, 2),
      });

      if (!res.ok) {
        if (res.status === 401 && auth && token.value) {
          clearSession();
          tab.value = 'auth';
          throw new Error('Сессия истекла. Войдите снова.');
        }
        throw new Error(errorText(data, res.status));
      }
      return data;
    }

    async function run(fn) {
      busy.value = true;
      try { return await fn(); }
      catch (e) { notify(e.message, 'error'); }
      finally { busy.value = false; }
    }

    /* ---------- сессия и профиль ---------- */
    function syncProfileForm() {
      if (!user.value) return;
      profileForm.full_name = user.value.full_name || '';
      profileForm.email = user.value.email || '';
    }

    function clearSession() {
      token.value = null;
      user.value = null;
      localStorage.removeItem(TOKEN_KEY);
      cart.value = { items: [], total: 0, items_count: 0 };
      orders.value = [];
      sellerOrders.value = [];
      sellerProducts.value = [];
      editingProductId.value = null;
    }

    async function loadMe(quiet = false) {
      user.value = await api('GET', '/users/me', { quiet });
      syncProfileForm();
    }

    async function updateProfile() {
      await run(async () => {
        const body = {};
        if (profileForm.full_name !== (user.value.full_name || '')) body.full_name = profileForm.full_name || null;
        if (profileForm.email && profileForm.email !== user.value.email) body.email = profileForm.email;
        if (!Object.keys(body).length) { notify('Нет изменений для сохранения', 'warn'); return; }
        user.value = await api('PATCH', '/users/me', { body });
        syncProfileForm();
        notify('Профиль обновлён');
      });
    }

    async function changePassword() {
      await run(async () => {
        await api('POST', '/users/me/change-password', { body: { ...passwordForm } });
        passwordForm.old_password = '';
        passwordForm.new_password = '';
        notify('Пароль успешно изменён');
      });
    }

    async function login() {
      await run(async () => {
        const data = await api('POST', '/auth/login', { body: { ...loginForm }, auth: false });
        token.value = data.access_token;
        localStorage.setItem(TOKEN_KEY, token.value);
        await loadMe();
        loginForm.password = '';
        notify(`Добро пожаловать, ${user.value.full_name || user.value.username}!`);
        tab.value = 'catalog';
        loadCart(true);
      });
    }

    async function register() {
      await run(async () => {
        const wantedRole = regForm.role;
        const payload = {
          username: regForm.username,
          email: regForm.email,
          password: regForm.password,
          role: wantedRole,
        };
        if (regForm.full_name) payload.full_name = regForm.full_name;

        const created = await api('POST', '/auth/register', { body: payload, auth: false });

        if (wantedRole === 'seller' && created.role !== 'seller') {
          notify('Аккаунт создан, но сервер назначил роль «buyer». Роль seller выдаётся через БД.', 'warn');
        }

        const data = await api('POST', '/auth/login', {
          body: { email: regForm.email, password: regForm.password }, auth: false,
        });
        token.value = data.access_token;
        localStorage.setItem(TOKEN_KEY, token.value);
        await loadMe();
        regForm.password = '';
        if (wantedRole !== 'seller' || created.role === 'seller') notify('Аккаунт создан, вы вошли в систему');
        tab.value = 'catalog';
      });
    }

    async function logout() {
      await run(async () => {
        try { await api('POST', '/auth/logout'); }
        catch (e) { /* токен всё равно удаляем локально */ }
        clearSession();
        tab.value = 'catalog';
        notify('Вы вышли из аккаунта');
      });
    }

    /* ---------- каталог ---------- */
    async function loadCategories(quiet = false) {
      categories.value = await api('GET', '/categories/', { quiet });
    }

    async function loadProducts(quiet = false) {
      loading.catalog = true;
      try {
        const path = selectedCategory.value === null
          ? '/products/'
          : `/products/category/${selectedCategory.value}`;
        const data = await api('GET', path, { quiet });
        products.value = data.products;
        data.products.forEach((p) => (productNames[p.id] = p.name));
      } finally {
        loading.catalog = false;
      }
    }

    async function loadCatalog() {
      try { await loadCategories(); } catch (e) { notify(e.message, 'error'); }
      try { await loadProducts(); } catch (e) { notify(e.message, 'error'); }
    }

    function selectCategory(id) {
      selectedCategory.value = id;
      run(loadProducts);
    }

    async function addToCart(product) {
      if (!user.value) {
        notify('Войдите, чтобы добавлять товары в корзину', 'warn');
        tab.value = 'auth';
        return;
      }
      await run(async () => {
        cart.value = await api('POST', '/cart/add', { body: { product_id: product.id, quantity: 1 } });
        notify(`«${product.name}» добавлен в корзину`);
      });
    }

    /* ---------- продавец ---------- */
    function autoSlug() {
      if (!catSlugTouched.value) catForm.slug = slugify(catForm.name);
    }

    async function createCategory() {
      await run(async () => {
        const c = await api('POST', '/categories/', { body: { name: catForm.name, slug: catForm.slug } });
        notify(`Категория «${c.name}» создана`);
        catForm.name = '';
        catForm.slug = '';
        catSlugTouched.value = false;
        await loadCategories();
      });
    }

    function startEditProduct(p) {
      editingProductId.value = p.id;
      Object.assign(prodForm, {
        name: p.name,
        description: p.description || '',
        price: p.price,
        category_id: p.category_id,
        image_url: p.image_url || '',
      });
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    function cancelEditProduct() {
      editingProductId.value = null;
      Object.assign(prodForm, { name: '', description: '', price: null, category_id: '', image_url: '' });
    }

    async function submitProduct() {
      await run(async () => {
        const body = {
          name: prodForm.name,
          description: prodForm.description || null,
          price: prodForm.price,
          category_id: prodForm.category_id,
          image_url: prodForm.image_url || null,
        };
        if (editingProductId.value) {
          const p = await api('PATCH', `/products/${editingProductId.value}`, { body });
          notify(`Товар «${p.name}» обновлён`);
          cancelEditProduct();
        } else {
          const p = await api('POST', '/products/', { body });
          notify(`Товар «${p.name}» добавлен`);
          Object.assign(prodForm, { name: '', description: '', price: null, image_url: '' });
        }
        await loadProducts(true);
        await loadSellerProducts(true);
      });
    }

    async function loadSellerProducts(quiet = false) {
      const data = await api('GET', '/products/my', { quiet });
      sellerProducts.value = data.products;
      data.products.forEach((p) => (productNames[p.id] = p.name));
    }

    async function loadSellerData(quiet = false) {
      try { await loadCategories(quiet); } catch (e) { notify(e.message, 'error'); }
      try { await loadSellerProducts(quiet); } catch (e) { notify(e.message, 'error'); }
    }

    async function refreshAfterDelete() {
      await loadSellerData(true);
      try { await loadProducts(true); } catch (e) { /* список каталога обновится при переходе */ }
    }

    async function deleteProduct(p) {
      if (!confirm(`Удалить товар «${p.name}»?`)) return;
      if (editingProductId.value === p.id) cancelEditProduct();
      await run(async () => {
        try {
          await api('DELETE', `/products/${p.id}`);
        } catch (e) {
          await refreshAfterDelete();
          if (sellerProducts.value.some((x) => x.id === p.id)) throw e;
        }
        await refreshAfterDelete();
        notify(`Товар «${p.name}» удалён`);
      });
    }

    async function deleteCategory(c) {
      const n = sellerProducts.value.filter((p) => p.category_id === c.id).length;
      const extra = n ? `\n\nВместе с ней будут удалены ваши товары: ${n} шт.` : '';
      if (!confirm(`Удалить категорию «${c.name}»?${extra}`)) return;
      await run(async () => {
        try {
          await api('DELETE', `/categories/${c.id}`);
        } catch (e) {
          await refreshAfterDelete();
          if (categories.value.some((x) => x.id === c.id)) throw e;
        }
        if (selectedCategory.value === c.id) selectedCategory.value = null;
        await refreshAfterDelete();
        notify(`Категория «${c.name}» удалена`);
      });
    }

    /* ---------- корзина ---------- */
    async function loadCart(silent = false) {
      if (!user.value) return;
      if (!silent) loading.cart = true;
      try {
        cart.value = await api('GET', '/cart/');
      } catch (e) {
        notify(e.message, 'error');
      } finally {
        loading.cart = false;
      }
    }

    async function changeQty(item, qty) {
      if (qty < 1) return removeItem(item);
      await run(async () => {
        cart.value = await api('PUT', '/cart/update', { body: { product_id: item.product_id, quantity: qty } });
      });
    }

    async function removeItem(item) {
      await run(async () => {
        cart.value = await api('DELETE', `/cart/remove/${item.product_id}`);
      });
    }

    async function checkout() {
      await run(async () => {
        const order = await api('POST', '/orders/');
        notify(`Заказ №${order.id} оформлен`);
        cart.value = { items: [], total: 0, items_count: 0 };
        await goTo('orders');
      });
    }

    /* ---------- заказы покупателя ---------- */
    async function loadOrders() {
      loading.orders = true;
      try {
        // справочник имён грузим тихо, чтобы в инспекторе остался ответ GET /orders/
        const all = await api('GET', '/products/', { quiet: true });
        all.products.forEach((p) => (productNames[p.id] = p.name));
        const list = await api('GET', '/orders/');
        orders.value = [...list].sort((a, b) => b.id - a.id);
      } catch (e) {
        notify(e.message, 'error');
      } finally {
        loading.orders = false;
      }
    }

    async function cancelOrder(order) {
      if (!confirm(`Отменить заказ №${order.id}?`)) return;
      await run(async () => {
        const updated = await api('PATCH', `/orders/${order.id}/status`, { body: { status: 'Cancelled' } });
        order.status = updated.status;
        order.ttl_seconds = null;
        const inSeller = sellerOrders.value.find((x) => x.id === order.id);
        if (inSeller) {
          inSeller.status = updated.status;
          inSeller.ttl_seconds = null;
        }
        notify(`Заказ №${order.id} отменён`);
      });
    }

    /* ---------- заказы с товарами продавца ---------- */
    async function loadSellerOrders(quiet = false) {
      loading.sellerOrders = true;
      try {
        try { await loadSellerProducts(true); } catch (e) { /* имена товаров не критичны */ }
        const list = await api('GET', '/orders/seller', { quiet });
        sellerOrders.value = [...list].sort((a, b) => b.id - a.id);
      } catch (e) {
        if (!quiet) notify(e.message, 'error');
      } finally {
        loading.sellerOrders = false;
      }
    }

    async function confirmVendorItem(order, itemId, decision) {
      if (decision === 'Rejected' && !confirm(`Отметить, что товара нет в наличии? Позиция будет исключена из заказа №${order.id}.`)) {
        return;
      }
      await run(async () => {
        const updated = await api('PATCH', `/orders/${order.id}/vendor-confirm`, {
          body: { decisions: { [itemId]: decision } },
        });
        notify(decision === 'Confirmed' ? 'Позиция подтверждена' : 'Позиция отклонена');
        await loadSellerOrders(true);
        const inBuyer = orders.value.find((x) => x.id === updated.id);
        if (inBuyer) Object.assign(inBuyer, updated);
      });
    }

    async function updateSellerOrderStatus(order, newStatus) {
      await run(async () => {
        try {
          const updated = await api('PATCH', `/orders/${order.id}/status`, { body: { status: newStatus } });
          order.status = updated.status;
          const inBuyer = orders.value.find((x) => x.id === order.id);
          if (inBuyer) inBuyer.status = updated.status;
          notify(`Статус заказа №${order.id} изменён на «${updated.status}»`);
        } catch (e) {
          await loadSellerOrders(true); // вернуть селектор к реальному значению
          throw e;
        }
      });
    }

    /* ---------- навигация ---------- */
    async function goTo(id) {
      tab.value = id;
      if (id === 'cart') await loadCart();
      if (id === 'orders') await loadOrders();
      if (id === 'catalog') await run(loadCatalog);
      if (id === 'seller') await run(() => loadSellerData());
      if (id === 'profile') {
        await run(() => loadMe());
        if (isSeller.value) await loadSellerOrders();
      }
    }

    /* ---------- таймер и старт ---------- */
    let ttlTimer = null;

    onMounted(async () => {
      ttlTimer = setInterval(() => {
        for (const o of orders.value) {
          if (typeof o.ttl_seconds === 'number' && o.ttl_seconds > 0) o.ttl_seconds -= 1;
        }
        for (const o of sellerOrders.value) {
          if (typeof o.ttl_seconds === 'number' && o.ttl_seconds > 0) o.ttl_seconds -= 1;
        }
      }, 1000);

      if (token.value) {
        try { await loadMe(true); }
        catch { clearSession(); }
      }
      await run(async () => {
        await loadCatalog();
        if (user.value) await loadCart(true);
      });
    });

    onUnmounted(() => {
      clearInterval(ttlTimer);
    });

    return {
      tab, tabs, authMode, busy, loading, toast, inspector, inspectorStatusClass,
      user, isSeller, categories, products, selectedCategory, productNames,
      sellerProducts, editingProductId, deleteProduct, deleteCategory,
      startEditProduct, cancelEditProduct, submitProduct,
      cart, orders, sellerOrders, ORDER_STATUSES, canCancel, cancelOrder,
      loadOrders, loadSellerOrders, confirmVendorItem, updateSellerOrderStatus,
      loginForm, regForm, profileForm, passwordForm, catForm, catSlugTouched, prodForm,
      money, dateTime, statusClass, formatTimer, vendorStatusLabel, vendorStatusClass,
      login, register, logout, updateProfile, changePassword,
      goTo, selectCategory, addToCart,
      autoSlug, createCategory,
      changeQty, removeItem, checkout,
    };
  },
}).mount('#app');
