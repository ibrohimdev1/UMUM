/**
 * UMUM Marketplace — Global Animation & Micro-Interaction Engine
 * Smooth 60fps GPU-accelerated animations with reduced-motion support.
 */
(function () {
    'use strict';

    const prefersReducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    document.addEventListener('DOMContentLoaded', function () {
        initActiveNavLink();
        initScrollProgressAndNavbar();
        initBackToTop();

        if (!prefersReducedMotion) {
            initScrollReveal();
            initHeroSubtleParallax();
        }
    });

    /**
     * 1. Highlight the current page's nav link accurately for the animated underline
     */
    function initActiveNavLink() {
        const navLinks = document.querySelectorAll('.main-navbar .nav-link[href]');
        if (!navLinks.length) return;

        const currentPath = window.location.pathname;
        let matched = false;

        navLinks.forEach(function (link) {
            const href = link.getAttribute('href');
            link.classList.remove('active');
            if (href === '/' && currentPath === '/') {
                link.classList.add('active');
                matched = true;
            } else if (href && href !== '/' && currentPath.startsWith(href)) {
                link.classList.add('active');
                matched = true;
            }
        });

        if (!matched && currentPath === '/') {
            const homeLink = document.querySelector('.main-navbar .nav-link[href="/"]');
            if (homeLink) homeLink.classList.add('active');
        }
    }

    /**
     * 2. Scroll Progress Bar + Sticky Navbar Morphing
     */
    function initScrollProgressAndNavbar() {
        const header = document.querySelector('.header-wrapper');
        let progressBar = document.querySelector('.umum-scroll-progress');

        if (!progressBar) {
            progressBar = document.createElement('div');
            progressBar.className = 'umum-scroll-progress';
            progressBar.setAttribute('aria-hidden', 'true');
            document.body.prepend(progressBar);
        }

        let ticking = false;

        function onScroll() {
            if (!ticking) {
                window.requestAnimationFrame(function () {
                    const scrollY = window.scrollY || window.pageYOffset;
                    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
                    const progress = docHeight > 0 ? Math.min(100, (scrollY / docHeight) * 100) : 0;

                    progressBar.style.width = progress.toFixed(2) + '%';

                    if (header) {
                        if (scrollY > 36) {
                            header.classList.add('is-scrolled');
                        } else {
                            header.classList.remove('is-scrolled');
                        }
                    }
                    ticking = false;
                });
                ticking = true;
            }
        }

        window.addEventListener('scroll', onScroll, { passive: true });
        onScroll();
    }

    /**
     * 3. Floating Back-to-Top Button (bottom-left so it never overlaps AI chat on bottom-right)
     */
    function initBackToTop() {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'umum-back-to-top';
        btn.setAttribute('aria-label', 'Tepaga qaytish');
        btn.setAttribute('title', 'Tepaga qaytish');
        btn.innerHTML = '<i class="fas fa-arrow-up"></i>';
        document.body.appendChild(btn);

        btn.addEventListener('click', function () {
            window.scrollTo({ top: 0, behavior: prefersReducedMotion ? 'auto' : 'smooth' });
        });

        let ticking = false;
        function toggleVisibility() {
            if (!ticking) {
                window.requestAnimationFrame(function () {
                    const show = (window.scrollY || window.pageYOffset) > 340;
                    btn.classList.toggle('is-visible', show);
                    ticking = false;
                });
                ticking = true;
            }
        }

        window.addEventListener('scroll', toggleVisibility, { passive: true });
        toggleVisibility();
    }

    /**
     * 4. Staggered Scroll-Reveal via IntersectionObserver
     */
    function initScrollReveal() {
        if (!('IntersectionObserver' in window)) return;

        // Auto-tag cards inside grids if not already marked
        const autoGroups = [
            { parentSelector: '.row', itemSelector: ':scope > [class*="col-"] .category-card' },
            { parentSelector: '.row', itemSelector: ':scope > [class*="col-"] .listing-card' }
        ];

        autoGroups.forEach(function (group) {
            document.querySelectorAll(group.parentSelector).forEach(function (row) {
                const items = row.querySelectorAll(group.itemSelector);
                if (!items.length) return;
                items.forEach(function (card, idx) {
                    const col = card.closest('[class*="col-"]') || card;
                    if (!col.classList.contains('umum-reveal')) {
                        col.classList.add('umum-reveal');
                        col.style.transitionDelay = Math.min(idx * 65, 420) + 'ms';
                    }
                });
            });
        });

        const revealTargets = document.querySelectorAll('.umum-reveal');
        if (!revealTargets.length) return;

        document.documentElement.classList.add('umum-anim-ready');

        const observer = new IntersectionObserver(function (entries, obs) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    const el = entry.target;
                    const customDelay = el.getAttribute('data-delay');
                    if (customDelay) {
                        el.style.transitionDelay = customDelay + 'ms';
                    }
                    el.classList.add('is-visible');
                    obs.unobserve(el);
                }
            });
        }, {
            threshold: 0.08,
            rootMargin: '0px 0px -30px 0px'
        });

        revealTargets.forEach(function (el) {
            observer.observe(el);
        });

        // Safety fallback: reveal anything still unseen near viewport after 1.2s
        setTimeout(function () {
            revealTargets.forEach(function (el) {
                const rect = el.getBoundingClientRect();
                if (rect.top < window.innerHeight + 80) {
                    el.classList.add('is-visible');
                }
            });
        }, 1200);
    }

    /**
     * 5. Subtle Hero Parallax on Desktop
     */
    function initHeroSubtleParallax() {
        const hero = document.querySelector('.hero-fullscreen');
        const heroContent = document.querySelector('.hero-content');
        if (!hero || !heroContent) return;

        let ticking = false;
        window.addEventListener('scroll', function () {
            if (window.innerWidth < 768) return;
            if (!ticking) {
                window.requestAnimationFrame(function () {
                    const y = window.scrollY || window.pageYOffset;
                    const heroHeight = hero.offsetHeight;
                    if (y <= heroHeight) {
                        const offset = Math.min(y * 0.22, 110);
                        const opacity = Math.max(0.25, 1 - (y / (heroHeight * 0.95)));
                        heroContent.style.transform = 'translate3d(0, ' + offset.toFixed(1) + 'px, 0)';
                        heroContent.style.opacity = opacity.toFixed(3);
                    }
                    ticking = false;
                });
                ticking = true;
            }
        }, { passive: true });
    }
})();
