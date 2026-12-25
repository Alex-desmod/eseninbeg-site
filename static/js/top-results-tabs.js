// Switch between distances in the "Top-10 results" block.

(function () {
    const root = document.getElementById('top-results');
    if (!root) return;

    const tabs = Array.from(root.querySelectorAll('[data-top-results-tab]'));
    const panels = Array.from(root.querySelectorAll('[data-top-results-panel]'));
    if (tabs.length < 2) return;

    const activeClasses = ['border-brand-dark', 'bg-brand-dark', 'text-white'];
    const inactiveClasses = ['border-neutral-300', 'text-neutral-600', 'hover:border-neutral-500'];

    const activate = (index, focusTab = false) => {
        tabs.forEach((tab, tabIndex) => {
            const isActive = tabIndex === index;

            tab.setAttribute('aria-selected', String(isActive));
            tab.tabIndex = isActive ? 0 : -1;
            activeClasses.forEach((className) => tab.classList.toggle(className, isActive));
            inactiveClasses.forEach((className) => tab.classList.toggle(className, !isActive));

            if (isActive && focusTab) tab.focus();
        });

        panels.forEach((panel, panelIndex) => {
            panel.hidden = panelIndex !== index;
        });
    };

    tabs.forEach((tab, index) => {
        tab.addEventListener('click', () => activate(index));

        tab.addEventListener('keydown', (event) => {
            if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;

            event.preventDefault();
            const direction = event.key === 'ArrowRight' ? 1 : -1;
            const nextIndex = (index + direction + tabs.length) % tabs.length;
            activate(nextIndex, true);
        });
    });
})();
