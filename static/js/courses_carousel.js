// FILE: static/js/courses_carousel.js
// Courses Carousel & Subscription Handler using Swiper.js

(function() {
  'use strict';

  // Initialize Swiper carousel
  function initCarousel() {
    const coursesCarousel = document.querySelector('.courses-carousel');
    if (!coursesCarousel) return;

    // Check if Swiper is loaded
    if (typeof Swiper === 'undefined') {
      console.warn('Swiper.js not loaded. Loading from CDN...');
      loadSwiper(() => initCarousel());
      return;
    }

    new Swiper('.courses-carousel', {
      slidesPerView: 1,
      spaceBetween: 20,
      loop: false,
      lazy: {
        loadPrevNext: true,
        loadPrevNextAmount: 2
      },
      breakpoints: {
        640: {
          slidesPerView: 2,
          spaceBetween: 24
        },
        1024: {
          slidesPerView: 3,
          spaceBetween: 24
        },
        1280: {
          slidesPerView: 4,
          spaceBetween: 24
        }
      },
      navigation: {
        nextEl: '.swiper-button-next',
        prevEl: '.swiper-button-prev'
      },
      pagination: {
        el: '.swiper-pagination',
        clickable: true,
        dynamicBullets: true
      },
      keyboard: {
        enabled: true,
        onlyInViewport: true
      },
      a11y: {
        prevSlideMessage: 'الدورة السابقة',
        nextSlideMessage: 'الدورة التالية',
        firstSlideMessage: 'هذه هي الدورة الأولى',
        lastSlideMessage: 'هذه هي الدورة الأخيرة'
      }
    });
  }

  // Load Swiper from CDN if not present
  function loadSwiper(callback) {
    if (document.querySelector('script[src*="swiper"]')) return;
    
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = 'https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.css';
    document.head.appendChild(link);

    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.js';
    script.onload = callback;
    document.body.appendChild(script);
  }

  // Handle course subscription
  function handleSubscribe(courseId, button) {
    // Check if user is logged in (you can check for a global variable or cookie)
    const isLoggedIn = window.ELITE_USER_LOGGED_IN || false;
    
    if (!isLoggedIn) {
      // Redirect to login with return URL
      const returnUrl = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = `/login?next=${returnUrl}`;
      return;
    }

    // Disable button and show loading state
    const originalText = button.textContent;
    button.disabled = true;
    button.classList.add('loading-shimmer');
    button.setAttribute('aria-busy', 'true');
    button.textContent = 'جاري الاشتراك...';

    // Get CSRF token if available
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

    // Make subscription request
    fetch(`/courses/${courseId}/subscribe`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
        'X-Requested-With': 'XMLHttpRequest'
      },
      credentials: 'same-origin',
      body: JSON.stringify({ course_id: courseId })
    })
    .then(response => {
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      return response.json();
    })
    .then(data => {
      if (data.success) {
        // Success state
        button.textContent = 'تم الاشتراك ✓';
        button.classList.remove('loading-shimmer');
        button.classList.add('bg-green-500');
        button.setAttribute('aria-busy', 'false');
        button.disabled = true;
        
        // Show success message
        showNotification('تم الاشتراك في الدورة بنجاح!', 'success');
        
        // Update button after 3 seconds
        setTimeout(() => {
          button.textContent = 'مشترك';
          button.classList.add('opacity-75');
        }, 3000);
      } else {
        throw new Error(data.message || 'فشل الاشتراك');
      }
    })
    .catch(error => {
      console.error('Subscription error:', error);
      button.disabled = false;
      button.classList.remove('loading-shimmer');
      button.setAttribute('aria-busy', 'false');
      button.textContent = originalText;
      
      // Show error message
      showNotification(error.message || 'حدث خطأ أثناء الاشتراك. يرجى المحاولة مرة أخرى.', 'error');
    });
  }

  // Show notification toast
  function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `fixed top-4 left-4 z-50 px-6 py-4 rounded-lg glass-card ${
      type === 'success' ? 'border-green-500' : type === 'error' ? 'border-red-500' : 'border-blue-500'
    }`;
    notification.setAttribute('role', 'alert');
    notification.setAttribute('aria-live', 'polite');
    notification.textContent = message;
    
    document.body.appendChild(notification);
    
    // Animate in
    setTimeout(() => {
      notification.style.opacity = '1';
      notification.style.transform = 'translateY(0)';
    }, 10);
    
    // Remove after 5 seconds
    setTimeout(() => {
      notification.style.opacity = '0';
      notification.style.transform = 'translateY(-20px)';
      setTimeout(() => notification.remove(), 300);
    }, 5000);
  }

  // Attach subscribe handlers to all subscribe buttons
  function attachSubscribeHandlers() {
    document.querySelectorAll('[data-course-subscribe]').forEach(button => {
      button.addEventListener('click', (e) => {
        e.preventDefault();
        const courseId = button.getAttribute('data-course-subscribe');
        if (courseId) {
          handleSubscribe(courseId, button);
        }
      });
    });
  }

  // Initialize on DOM ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      initCarousel();
      attachSubscribeHandlers();
    });
  } else {
    initCarousel();
    attachSubscribeHandlers();
  }

  // Re-attach handlers when new courses are loaded dynamically
  const observer = new MutationObserver(() => {
    attachSubscribeHandlers();
  });

  const coursesContainer = document.querySelector('.courses-container');
  if (coursesContainer) {
    observer.observe(coursesContainer, { childList: true, subtree: true });
  }

  // Export for external use
  window.EliteCourses = {
    subscribe: handleSubscribe,
    showNotification: showNotification
  };
})();
