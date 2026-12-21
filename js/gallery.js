(() => {
  const gallery = document.querySelector('#gallery');
  if (!gallery) return;
  const dialog = gallery.querySelector('dialog');
  const strip = dialog.querySelector('.gallery-strip');
  const templates = [...strip.querySelectorAll('template')];
  if (!templates.length || !dialog.showModal) return;
  const albums = dialog.querySelector('.gallery-albums');
  const reader = dialog.querySelector('.gallery-reader');
  const back = dialog.querySelector('.gallery-back');
  const arrows = [...dialog.querySelectorAll('[data-step]')];
  let tiles = [];
  let selected;
  let albumScroll = 0;
  const full = dialog.querySelector('.gallery-full');
  const caption = dialog.querySelector('strong');
  const photoLabel = dialog.querySelector('.gallery-photo-label');
  const detail = dialog.querySelector('.gallery-detail');
  let index = 0;
  let revision = 0;
  const wrap = n => (n + tiles.length) % tiles.length;

  // 先解码再替换，快速切换时仅显示最后一次选择。
  async function show(i) {
    index = wrap(i);
    const request = ++revision;
    const item = tiles[index].dataset;
    const photo = new Image();
    photo.src = item.src;
    try {
      await photo.decode();
    } catch {
      if (request !== revision || !dialog.open) return;
      full.removeAttribute('src');
      full.alt = '';
      photoLabel.textContent = item.title;
      detail.textContent = '图片加载失败，请切换作品或点击缩略图重试。';
      return;
    }
    if (request !== revision || !dialog.open) return;
    full.src = item.src;
    full.alt = item.title;
    photoLabel.textContent = item.title + ' · ' + (index + 1) + '/' + tiles.length;
    detail.textContent = [item.author, item.detail].filter(Boolean).join(' · ');
    tiles.forEach((tile, n) => tile.setAttribute('aria-pressed', String(n === index)));
    const rect = tiles[index].getBoundingClientRect();
    const bounds = strip.getBoundingClientRect();
    if (rect.left < bounds.left || rect.right > bounds.right) {
      strip.scrollLeft += rect.left - bounds.left + (rect.width - bounds.width) / 2;
    }
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      full.animate?.([{opacity: .78}, {opacity: 1}], {duration: 150});
    }
    if (!navigator.connection?.saveData && tiles.length > 1) {
      for (const n of new Set([wrap(index - 1), wrap(index + 1)])) {
        const adjacent = new Image();
        adjacent.fetchPriority = 'low';
        adjacent.src = tiles[n].dataset.src;
      }
    }
  }

  function overview() {
    revision++;
    reader.hidden = back.hidden = true;
    arrows.forEach(button => { button.hidden = true; });
    albums.hidden = false;
    caption.textContent = '建筑与画廊';
    dialog.scrollTop = albumScroll;
  }

  templates.forEach(template => {
    const photos = [...template.content.querySelectorAll('button')];
    if (!photos.length) return;
    const cover = document.createElement('button');
    cover.dataset.album = template.dataset.album;
    const thumb = photos[0].querySelector('img').cloneNode();
    thumb.alt = '';
    const name = document.createElement('strong');
    name.textContent = template.dataset.album;
    const count = document.createElement('small');
    count.textContent = photos.length + ' 张';
    const meta = document.createElement('span');
    meta.className = 'gallery-card-meta';
    meta.append(name, count);
    cover.append(thumb, meta);
    albums.append(cover);
    cover.onclick = () => {
      selected = cover;
      albumScroll = dialog.scrollTop;
      strip.replaceChildren(template.content.cloneNode(true));
      tiles = [...strip.querySelectorAll('button')];
      tiles.forEach((tile, i) => { tile.onclick = () => show(i); });
      albums.hidden = true;
      reader.hidden = back.hidden = false;
      arrows.forEach(button => { button.hidden = tiles.length < 2; });
      strip.hidden = tiles.length < 2;
      full.removeAttribute('src');
      caption.textContent = template.dataset.album;
      photoLabel.textContent = '正在加载…';
      detail.textContent = '';
      dialog.scrollTop = 0;
      back.focus({preventScroll: true});
      show(0);
    };
  });
  back.onclick = () => {
    overview();
    selected.focus({preventScroll: true});
  };
  gallery.querySelector('.gallery-open').onclick = () => {
    albumScroll = 0;
    overview();
    dialog.showModal();
  };
  arrows.forEach(button => {
    button.onclick = () => show(index + Number(button.dataset.step));
  });
  dialog.querySelector('.gallery-close').onclick = () => dialog.close();
  dialog.oncancel = event => {
    if (reader.hidden) return;
    event.preventDefault();
    back.click();
  };
  dialog.onclick = event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  };
  dialog.onkeydown = event => {
    if (reader.hidden || tiles.length < 2 || event.altKey || event.ctrlKey || event.metaKey) return;
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    show(index + (event.key === 'ArrowLeft' ? -1 : 1));
  };

  // 仅对弹窗中的大图响应横滑，首页全景不绑定手势。
  let start;
  full.addEventListener('touchstart', event => {
    start = event.touches.length === 1 ? event.touches[0] : null;
  }, {passive: true});
  full.addEventListener('touchcancel', () => { start = null; }, {passive: true});
  full.addEventListener('touchend', event => {
    if (!start) return;
    const dx = event.changedTouches[0].clientX - start.clientX;
    const dy = event.changedTouches[0].clientY - start.clientY;
    start = null;
    if (Math.abs(dx) > Math.max(44, Math.abs(dy) * 1.5)) show(index + (dx < 0 ? 1 : -1));
  }, {passive: true});
  gallery.hidden = false;
})();
