
document.addEventListener('DOMContentLoaded', function() {
    // Enhanced search functionality with debouncing
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        let searchTimeout;
        searchInput.addEventListener('input', function() {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                performSearch(this.value);
            }, 300);
        });
    }

    function performSearch(searchTerm) {
        const term = searchTerm.toLowerCase();
        const transcriptCards = document.querySelectorAll('.transcript-card');
        let visibleCount = 0;
        
        transcriptCards.forEach((card, index) => {
            const ticketNumber = card.dataset.ticket?.toLowerCase() || '';
            const category = card.dataset.category?.toLowerCase() || '';
            const cardText = card.textContent.toLowerCase();
            
            const isVisible = ticketNumber.includes(term) || 
                            category.includes(term) || 
                            cardText.includes(term);
            
            if (isVisible) {
                card.style.display = 'block';
                card.style.animationDelay = `${visibleCount * 0.1}s`;
                card.classList.add('animate-slide-up');
                visibleCount++;
            } else {
                card.style.display = 'none';
            }
        });

        // Show "no results" message if needed
        updateNoResultsMessage(visibleCount === 0 && searchTerm.length > 0);
    }

    function updateNoResultsMessage(show) {
        let noResultsMsg = document.getElementById('noResultsMessage');
        
        if (show && !noResultsMsg) {
            noResultsMsg = document.createElement('div');
            noResultsMsg.id = 'noResultsMessage';
            noResultsMsg.className = 'col-span-full text-center py-12 animate-fade-in';
            noResultsMsg.innerHTML = `
                <div class="bg-white/90 backdrop-blur-sm rounded-2xl p-8 shadow-lg border border-white/20">
                    <i class="fas fa-search text-gray-400 text-4xl mb-4"></i>
                    <h3 class="text-xl font-semibold text-gray-700 mb-2">No results found</h3>
                    <p class="text-gray-500">Try adjusting your search terms</p>
                </div>
            `;
            
            const grid = document.querySelector('#transcriptsGrid') || document.querySelector('.transcript-grid');
            if (grid) grid.appendChild(noResultsMsg);
        } else if (!show && noResultsMsg) {
            noResultsMsg.remove();
        }
    }

    // Smooth scroll behavior for navigation
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });

    // Enhanced loading animation for view buttons
    const viewButtons = document.querySelectorAll('.view-btn, a[href*="view-transcript"]');
    viewButtons.forEach(button => {
        button.addEventListener('click', function() {
            if (this.target === '_blank') {
                const originalContent = this.innerHTML;
                this.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i>Opening...';
                this.style.pointerEvents = 'none';
                
                // Reset after 3 seconds
                setTimeout(() => {
                    this.innerHTML = originalContent;
                    this.style.pointerEvents = 'auto';
                }, 3000);
            }
        });
    });

    // Intersection Observer for animation triggers
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-slide-up');
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    // Observe elements for animation
    document.querySelectorAll('.transcript-card, .stat-card, .content-card').forEach(el => {
        observer.observe(el);
    });

    // Dynamic theme switching based on time of day
    function updateThemeBasedOnTime() {
        const hour = new Date().getHours();
        const body = document.body;
        
        if (hour >= 19 || hour <= 6) {
            // Evening/Night theme
            body.classList.add('dark-mode');
        } else {
            body.classList.remove('dark-mode');
        }
    }

    updateThemeBasedOnTime();

    // Auto-refresh data every 5 minutes
    setInterval(() => {
        if (document.visibilityState === 'visible') {
            // Only refresh if page is visible
            const refreshBtn = document.querySelector('[onclick*="reload"]');
            if (refreshBtn) {
                console.log('Auto-refreshing data...');
                // Could implement AJAX refresh here instead of full page reload
            }
        }
    }, 300000); // 5 minutes

    // Keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + K for search
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            if (searchInput) {
                searchInput.focus();
                searchInput.select();
            }
        }
        
        // Escape to clear search
        if (e.key === 'Escape' && searchInput) {
            searchInput.value = '';
            performSearch('');
        }
    });

    // Add tooltips to buttons
    const buttonsWithTooltips = document.querySelectorAll('[data-tooltip]');
    buttonsWithTooltips.forEach(button => {
        button.addEventListener('mouseenter', showTooltip);
        button.addEventListener('mouseleave', hideTooltip);
    });

    function showTooltip(e) {
        const tooltip = document.createElement('div');
        tooltip.className = 'fixed bg-gray-800 text-white px-2 py-1 rounded text-sm z-50 pointer-events-none';
        tooltip.textContent = e.target.dataset.tooltip;
        tooltip.id = 'tooltip';
        
        document.body.appendChild(tooltip);
        
        const rect = e.target.getBoundingClientRect();
        tooltip.style.left = rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2) + 'px';
        tooltip.style.top = rect.top - tooltip.offsetHeight - 8 + 'px';
    }

    function hideTooltip() {
        const tooltip = document.getElementById('tooltip');
        if (tooltip) tooltip.remove();
    }

    // Stats animation counter
    function animateCounters() {
        const counters = document.querySelectorAll('[data-counter]');
        counters.forEach(counter => {
            const target = parseInt(counter.dataset.counter);
            const increment = target / 50;
            let current = 0;
            
            const updateCounter = () => {
                if (current < target) {
                    current += increment;
                    counter.textContent = Math.ceil(current);
                    requestAnimationFrame(updateCounter);
                } else {
                    counter.textContent = target;
                }
            };
            
            updateCounter();
        });
    }

    // Run counter animation when stats come into view
    const statsObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateCounters();
                statsObserver.unobserve(entry.target);
            }
        });
    });

    const statsSection = document.querySelector('.transcript-stats, .grid');
    if (statsSection) {
        statsObserver.observe(statsSection);
    }

    console.log('✨ FxG Transcript Viewer initialized with enhanced features!');
});

// Add some CSS for dark mode and animations
const additionalStyles = `
    <style>
        .dark-mode {
            filter: brightness(0.9) hue-rotate(10deg);
        }
        
        @media (max-width: 768px) {
            .animate-slide-up {
                animation-duration: 0.4s;
            }
        }
        
        .group:hover .group-hover\\:animate-pulse {
            animation: pulse 1s ease-in-out infinite;
        }
        
        /* Custom scrollbar */
        ::-webkit-scrollbar {
            width: 8px;
        }
        
        ::-webkit-scrollbar-track {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 4px;
        }
        
        ::-webkit-scrollbar-thumb {
            background: rgba(102, 126, 234, 0.5);
            border-radius: 4px;
        }
        
        ::-webkit-scrollbar-thumb:hover {
            background: rgba(102, 126, 234, 0.7);
        }
    </style>
`;

document.head.insertAdjacentHTML('beforeend', additionalStyles);
