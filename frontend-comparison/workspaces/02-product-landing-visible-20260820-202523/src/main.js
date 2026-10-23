import './style.css'

/* ============================================
   Product data
   ============================================ */
const COLORS = [
  {
    id: 'midnight',
    label: 'Midnight Black',
    primary: '#6366f1',
    fill: '#1a1a2e',
    accent: '#818cf8',
    shell: '#16162a',
    ring: '#2a2a4a',
    glow: 'rgba(99, 102, 241, 0.2)',
  },
  {
    id: 'pearl',
    label: 'Pearl White',
    primary: '#a855f7',
    fill: '#f0f0f5',
    accent: '#c084fc',
    shell: '#e8e8f0',
    ring: '#d0d0e0',
    glow: 'rgba(168, 85, 247, 0.2)',
  },
  {
    id: 'sage',
    label: 'Sage Green',
    primary: '#22c55e',
    fill: '#0f2e1a',
    accent: '#4ade80',
    shell: '#0d2816',
    ring: '#1a4a2a',
    glow: 'rgba(34, 197, 94, 0.2)',
  },
  {
    id: 'rose',
    label: 'Rose Gold',
    primary: '#ec4899',
    fill: '#2a1020',
    accent: '#f472b6',
    shell: '#240d1a',
    ring: '#4a1a30',
    glow: 'rgba(236, 72, 153, 0.2)',
  },
]

const FEATURES = [
  {
    icon: '🎵',
    iconClass: 'purple',
    title: 'Immersive Sound',
    desc: 'Custom 11mm drivers with dual-layer diaphragms deliver studio-grade clarity across the entire frequency spectrum.',
    metric: '11mm',
    metricLabel: 'Driver',
  },
  {
    icon: '🔇',
    iconClass: 'green',
    title: 'Adaptive ANC',
    desc: 'Real-time noise cancellation that adapts to your environment, reducing ambient noise by up to 42dB.',
    metric: '-42dB',
    metricLabel: 'Noise Reduction',
  },
  {
    icon: '🔋',
    iconClass: 'amber',
    title: '40H Battery Life',
    desc: '10 hours per charge with 30 additional hours from the compact wireless charging case.',
    metric: '40h',
    metricLabel: 'Total Playback',
  },
  {
    icon: '🌊',
    iconClass: 'cyan',
    title: 'IPX5 Waterproof',
    desc: 'Sweat and water resistant for intense workouts and unexpected weather conditions.',
    metric: 'IPX5',
    metricLabel: 'Rating',
  },
  {
    icon: '⚡',
    iconClass: 'pink',
    title: 'Low Latency',
    desc: 'Game-ready 60ms low-latency mode ensures perfectly synchronized audio for gaming and video.',
    metric: '60ms',
    metricLabel: 'Latency',
  },
  {
    icon: '✨',
    iconClass: 'orange',
    title: 'Spatial Audio',
    desc: 'Head-tracking spatial audio with dynamic surround sound creates a cinematic listening experience.',
    metric: '360°',
    metricLabel: 'Soundstage',
  },
]

const SPECS = [
  { icon: '📡', label: 'Connectivity', value: 'Bluetooth 5.3 · Multipoint' },
  { icon: '🎤', label: 'Microphones', value: '6-mic array + AI noise suppression' },
  { icon: '📦', label: 'Case Charging', value: 'USB-C · Qi Wireless · 2h full charge' },
  { icon: '⚖️', label: 'Weight', value: '4.8g per earbud · 48g case' },
  { icon: '🎛️', label: 'Codecs', value: 'LDAC · AAC · SBC · LC3' },
  { icon: '🔄', label: 'Compatibility', value: 'iOS · Android · Windows · macOS' },
]

/* ============================================
   SVG Product Renderer
   ============================================ */
function renderEarbud(color, size = 280) {
  return `
    <svg width="${size}" height="${size}" viewBox="0 0 280 280" fill="none" xmlns="http://www.w3.org/2000/svg">
      <!-- Glow behind -->
      <ellipse cx="140" cy="150" rx="90" ry="70" fill="${color.glow}" opacity="0.4">
        <animate attributeName="opacity" values="0.3;0.6;0.3" dur="4s" repeatCount="indefinite"/>
      </ellipse>

      <!-- Case bottom shadow -->
      <ellipse cx="140" cy="230" rx="60" ry="10" fill="rgba(0,0,0,0.3)" opacity="0.4"/>

      <!-- Charging case -->
      <rect x="90" y="165" width="100" height="65" rx="20" fill="${color.shell}" stroke="${color.ring}" stroke-width="1.5"/>
      <rect x="95" y="170" width="90" height="55" rx="16" fill="${color.fill}" opacity="0.3"/>

      <!-- Case LED -->
      <circle cx="140" cy="215" r="4" fill="${color.accent}" opacity="0.8">
        <animate attributeName="opacity" values="0.4;0.9;0.4" dur="2s" repeatCount="indefinite"/>
      </circle>

      <!-- Left earbud -->
      <g transform="translate(105, 80) rotate(-15)">
        <ellipse cx="0" cy="0" rx="22" ry="30" fill="${color.shell}" stroke="${color.ring}" stroke-width="1.2"/>
        <ellipse cx="0" cy="-4" rx="16" ry="22" fill="${color.fill}"/>
        <ellipse cx="0" cy="-8" rx="8" ry="10" fill="${color.accent}" opacity="0.15"/>
        <circle cx="0" cy="-18" r="3" fill="${color.accent}" opacity="0.6"/>
      </g>

      <!-- Right earbud -->
      <g transform="translate(175, 80) rotate(15)">
        <ellipse cx="0" cy="0" rx="22" ry="30" fill="${color.shell}" stroke="${color.ring}" stroke-width="1.2"/>
        <ellipse cx="0" cy="-4" rx="16" ry="22" fill="${color.fill}"/>
        <ellipse cx="0" cy="-8" rx="8" ry="10" fill="${color.accent}" opacity="0.15"/>
        <circle cx="0" cy="-18" r="3" fill="${color.accent}" opacity="0.6"/>
      </g>

      <!-- Sound wave rings (left) -->
      <circle cx="105" cy="80" r="35" stroke="${color.accent}" stroke-width="0.8" opacity="0" fill="none">
        <animate attributeName="r" values="28;48;28" dur="3s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.3;0;0.3" dur="3s" repeatCount="indefinite"/>
      </circle>
      <circle cx="105" cy="80" r="35" stroke="${color.accent}" stroke-width="0.5" opacity="0" fill="none">
        <animate attributeName="r" values="28;55;28" dur="3s" begin="0.5s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0;0.2" dur="3s" begin="0.5s" repeatCount="indefinite"/>
      </circle>

      <!-- Sound wave rings (right) -->
      <circle cx="175" cy="80" r="35" stroke="${color.accent}" stroke-width="0.8" opacity="0" fill="none">
        <animate attributeName="r" values="28;48;28" dur="3s" begin="1s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.3;0;0.3" dur="3s" begin="1s" repeatCount="indefinite"/>
      </circle>
      <circle cx="175" cy="80" r="35" stroke="${color.accent}" stroke-width="0.5" opacity="0" fill="none">
        <animate attributeName="r" values="28;55;28" dur="3s" begin="1.5s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.2;0;0.2" dur="3s" begin="1.5s" repeatCount="indefinite"/>
      </circle>
    </svg>
  `
}

/* ============================================
   App Shell
   ============================================ */
const app = document.querySelector('#app')

app.innerHTML = `
  <!-- Navigation -->
  <nav class="nav" id="nav">
    <div class="nav-logo">
      <span class="nav-logo-icon">✦</span>
      AuraBuds
    </div>
    <button class="menu-toggle" id="menuToggle" aria-label="Toggle menu">☰</button>
    <ul class="nav-links" id="navLinks">
      <li><a href="#features">Features</a></li>
      <li><a href="#specs">Specs</a></li>
      <li><a href="#reviews">Reviews</a></li>
      <li><a href="#buy" class="nav-cta">Buy Now</a></li>
    </ul>
  </nav>

  <!-- Hero -->
  <section class="hero" id="hero">
    <div class="hero-bg">
      <div class="hero-bg-gradient"></div>
      <div class="hero-bg-grid"></div>
    </div>
    <div class="hero-content">
      <div class="hero-text">
        <div class="hero-badge">
          <span class="hero-badge-dot"></span>
          Available Now
        </div>
        <h1>Feel the<br><span class="highlight">Sound of Silence</span></h1>
        <p>Introducing AuraBuds Pro — premium wireless earbuds with adaptive noise cancellation, spatial audio, and 40 hours of battery life. Engineered for pure immersion.</p>
        <div class="hero-actions">
          <button class="btn btn-primary" onclick="document.getElementById('buy').scrollIntoView({behavior:'smooth'})">
            Shop Now →</button>
          <button class="btn btn-secondary" onclick="document.getElementById('features').scrollIntoView({behavior:'smooth'})">
            Learn More
          </button>
        </div>
      </div>
      <div class="hero-visual">
        <div class="hero-product-wrapper">
          <div class="hero-product-glow"></div>
          <div class="hero-product" id="heroProduct">${renderEarbud(COLORS[0], 400)}</div>
          <div class="float-element float-element-1">
            <span class="float-icon green">✓</span>
            40h Battery
          </div>
          <div class="float-element float-element-2">
            <span class="float-icon blue">♪</span>
            Spatial Audio
          </div>
          <div class="float-element float-element-3">
            <span class="float-icon pink">⚡</span>
            60ms Latency
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- Color Switcher -->
  <section class="section" id="colors">
    <div class="container color-switcher">
      <h2 class="section-title reveal">Choose Your Color</h2>
      <p class="section-subtitle reveal">Four stunning finishes, each crafted to match your style.</p>
      <div class="color-options" id="colorOptions">
        ${COLORS.map((c, i) => `
          <button class="color-option ${i === 0 ? 'active' : ''}" data-color="${c.id}">
            <div class="color-swatch">
              <div class="color-swatch-inner" style="background: ${c.fill}; border: 2px solid ${c.accent}40"></div>
            </div>
            <span class="color-label">${c.label}</span>
          </button>
        `).join('')}
      </div>
      <div class="product-display-container reveal-scale" id="colorDisplay">
        ${COLORS.map((c, i) => `
          <div class="product-color-view ${i === 0 ? 'active' : ''}" data-color="${c.id}">
            ${renderEarbud(c, 280)}
          </div>
        `).join('')}
      </div>
    </div>
  </section>

  <!-- Features -->
  <section class="section" id="features">
    <div class="container">
      <h2 class="section-title reveal">Engineered for Excellence</h2>
      <p class="section-subtitle reveal">Every detail meticulously designed to elevate your audio experience.</p>
      <div class="features-grid">
        ${FEATURES.map((f, i) => `
          <div class="feature-card reveal" style="transition-delay: ${i * 0.08}s">
            <div class="feature-icon ${f.iconClass}">${f.icon}</div>
            <h3>${f.title}</h3>
            <p>${f.desc}</p>
            <div class="feature-metric">${f.metric}</div>
          </div>
        `).join('')}
      </div>
    </div>
  </section>

  <!-- Specs -->
  <section class="section" id="specs">
    <div class="container">
      <h2 class="section-title reveal">Technical Specifications</h2>
      <p class="section-subtitle reveal">Built with cutting-edge technology for uncompromising performance.</p>
      <div class="specs-grid">
        ${SPECS.map((s, i) => `
          <div class="spec-item reveal" style="transition-delay: ${i * 0.06}s">
            <div class="spec-icon">${s.icon}</div>
            <div class="spec-info">
              <div class="spec-label">${s.label}</div>
              <div class="spec-value">${s.value}</div>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
  </section>

  <!-- Testimonial -->
  <section class="section" id="reviews">
    <div class="container">
      <div class="testimonial reveal-scale">
        <div class="testimonial-card">
          <div class="testimonial-stars">★★★★★</div>
          <p class="testimonial-quote">"The noise cancellation is absolutely incredible. I can finally focus on my music without any distractions. The spatial audio feels like I'm at a live concert. Best earbuds I've ever owned."</p>
          <div class="testimonial-author">
            <div class="testimonial-avatar">AL</div>
            <div>
              <div class="testimonial-name">Alex Liu</div>
              <div class="testimonial-title">Audio Engineer, Tokyo</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- CTA / Buy -->
  <section class="cta-section" id="buy">
    <div class="container">
      <div class="cta-content">
        <h2 class="reveal">Start Your Journey</h2>
        <p class="reveal">Free shipping · 30-day risk-free trial · 2-year warranty</p>
        <div class="pricing reveal">
          <span class="price-current">$199</span>
          <span class="price-original">$249</span>
          <span class="price-badge">Save 20%</span>
        </div>
        <div class="cta-buttons reveal">
          <button class="btn btn-primary" id="buyBtn">Add to Cart →</button>
          <button class="btn btn-secondary">Learn More</button>
        </div>
        <div class="trust-row reveal">
          <span class="trust-item">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            Free Shipping
          </span>
          <span class="trust-item">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            30-Day Trial
          </span>
          <span class="trust-item">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            2-Year Warranty
          </span>
        </div>
      </div>
    </div>
  </section>

  <!-- Footer -->
  <footer class="footer">
    <div class="container">
      <p>© 2026 AuraBuds. All rights reserved. Designed for the discerning ear.</p>
    </div>
  </footer>
`

/* ============================================
   Scroll Animation (Intersection Observer)
   ============================================ */
function initScrollReveal() {
  const revealElements = document.querySelectorAll('.reveal, .reveal-left, .reveal-right, .reveal-scale')

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible')
        }
      })
    },
    {
      threshold: 0.12,
      rootMargin: '0px 0px -40px 0px',
    }
  )

  revealElements.forEach((el) => observer.observe(el))
}

/* ============================================
   Navbar scroll effect
   ============================================ */
function initNavScroll() {
  const nav = document.getElementById('nav')

  window.addEventListener('scroll', () => {
    if (window.scrollY > 60) {
      nav.classList.add('scrolled')
    } else {
      nav.classList.remove('scrolled')
    }
  })
}

/* ============================================
   Mobile menu
   ============================================ */
function initMobileMenu() {
  const toggle = document.getElementById('menuToggle')
  const links = document.getElementById('navLinks')

  toggle.addEventListener('click', () => {
    links.classList.toggle('open')
    toggle.textContent = links.classList.contains('open') ? '✕' : '☰'
  })

  // Close on link click
  links.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      links.classList.remove('open')
      toggle.textContent = '☰'
    })
  })
}

/* ============================================
   Color Switcher
   ============================================ */
function initColorSwitcher() {
  const options = document.querySelectorAll('.color-option')
  const views = document.querySelectorAll('.product-color-view')
  const heroProduct = document.getElementById('heroProduct')

  options.forEach((opt) => {
    opt.addEventListener('click', () => {
      const colorId = opt.dataset.color
      const color = COLORS.find((c) => c.id === colorId)
      if (!color) return

      // Update active state
      options.forEach((o) => o.classList.remove('active'))
      opt.classList.add('active')

      // Update display views
      views.forEach((v) => {
        v.classList.toggle('active', v.dataset.color === colorId)
      })

      // Update hero product
      heroProduct.innerHTML = renderEarbud(color, 400)
    })
  })
}

/* ============================================
   Buy button toast
   ============================================ */
function initBuyButton() {
  const btn = document.getElementById('buyBtn')
  btn.addEventListener('click', () => {
    const toast = document.createElement('div')
    toast.textContent = '✓ Added to cart — thank you!'
    Object.assign(toast.style, {
      position: 'fixed',
      bottom: '32px',
      left: '50%',
      transform: 'translateX(-50%)',
      background: 'rgba(34, 197, 94, 0.15)',
      border: '1px solid rgba(34, 197, 94, 0.3)',
      color: '#4ade80',
      padding: '14px 28px',
      borderRadius: '100px',
      fontWeight: '600',
      fontSize: '0.95rem',
      backdropFilter: 'blur(16px)',
      zIndex: '9999',
      opacity: '0',
      transition: 'opacity 0.4s ease, transform 0.4s ease',
      transform: 'translateX(-50%) translateY(20px)',
    })
    document.body.appendChild(toast)
    requestAnimationFrame(() => {
      toast.style.opacity = '1'
      toast.style.transform = 'translateX(-50%) translateY(0)'
    })
    setTimeout(() => {
      toast.style.opacity = '0'
      toast.style.transform = 'translateX(-50%) translateY(20px)'
      setTimeout(() => toast.remove(), 400)
    }, 2500)
  })
}

/* ============================================
   Init
   ============================================ */
initScrollReveal()
initNavScroll()
initMobileMenu()
initColorSwitcher()
initBuyButton()
