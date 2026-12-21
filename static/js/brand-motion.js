(() => {
  const preference = matchMedia('(prefers-reduced-motion: reduce)');
  if (!('IntersectionObserver' in window) || !('ResizeObserver' in window)) return;
  const visible = new Set();
  const marks = new Map();
  let frame = 0;
  let lastDraw = 0;

  function draw({canvas, context, image, heart}, time) {
    const width = canvas.width / 1.4;
    const height = canvas.height / 1.4;
    context.clearRect(0, 0, canvas.width, canvas.height);
    const x = width * .2;
    const y = height * .2;
    const count = 36;
    const cycle = time % 3.4;
    const pulse = Math.exp(-Math.pow((cycle - .26) / .11, 2)) +
      .53 * Math.exp(-Math.pow((cycle - .65) / .14, 2));

    for (let i = 0; i < count; i++) {
      const position = i / count;
      if (heart) {
        const flame = Math.max(0, 1 - position / .47);
        const flicker = Math.sin(time * 12 - position * 20) * flame * flame;
        const swell = pulse * .065 * Math.sin(Math.PI * position);
        const row = image.naturalHeight / count;
        context.drawImage(image, 0, row * i, image.naturalWidth, row,
          x - width * swell / 2 + width * flicker * .024,
          y + height * (position - pulse * .018) - height * flame * (.024 + flicker * .016),
          width * (1 + swell), height / count + 1.3);
      } else {
        const wave = Math.sin(time * 6 - position * 9);
        const column = image.naturalWidth / count;
        context.drawImage(image, column * i, 0, column, image.naturalHeight,
          x + position * width, y + height * position * wave * .105,
          width / count + .8, height * (1 - position * .055 * wave));
      }
    }
    image.closest('.brand-flag, .hero-burning-heart').classList.add('brand-motion-active');
  }

  function tick(now) {
    frame = 0;
    if (preference.matches || document.hidden || !visible.size) return;
    if (now - lastDraw >= 32) {
      for (const element of visible) {
        const mark = marks.get(element);
        if (mark.ready) draw(mark, now / 1000);
      }
      lastDraw = now;
    }
    frame = requestAnimationFrame(tick);
  }

  function resume() {
    if (!frame && !preference.matches && !document.hidden && visible.size) frame = requestAnimationFrame(tick);
  }

  const intersection = new IntersectionObserver(entries => {
    for (const {target, isIntersecting} of entries) {
      if (isIntersecting) visible.add(target);
      else visible.delete(target);
    }
    resume();
  });

  for (const element of document.querySelectorAll('.brand-flag, .hero-burning-heart')) {
    const image = element.querySelector('img');
    if (!image) continue;
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');
    if (!context) continue;
    canvas.className = 'brand-motion-canvas';
    canvas.setAttribute('aria-hidden', 'true');
    element.append(canvas);
    const mark = {canvas, context, image, heart: element.classList.contains('hero-burning-heart'), ready: false};
    marks.set(element, mark);
    function size() {
      const {width, height, left, top} = image.getBoundingClientRect();
      const wrapper = element.getBoundingClientRect();
      const scale = Math.min(devicePixelRatio || 1, 2.5);
      canvas.width = Math.round(width * 1.4 * scale);
      canvas.height = Math.round(height * 1.4 * scale);
      canvas.style.width = width * 1.4 + 'px';
      canvas.style.height = height * 1.4 + 'px';
      canvas.style.left = left - wrapper.left - width * .2 + 'px';
      canvas.style.top = top - wrapper.top - height * .2 + 'px';
      mark.ready = Boolean(image.complete && image.naturalWidth && width && height);
      if (mark.ready && visible.has(element) && !preference.matches) draw(mark, performance.now() / 1000);
    }
    new ResizeObserver(size).observe(image);
    image.addEventListener('load', size);
    size();
    intersection.observe(element);
  }
  preference.addEventListener('change', resume);
  document.addEventListener('visibilitychange', resume);
})();
