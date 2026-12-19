// Heat tabs in the participants list: show one heat at a time inside each
// distance block. Delegated so it also works after htmx swaps.

(function () {
    function activate(tab) {
        const group = tab.closest('[data-heat-group]');
        if (!group) return;

        const heatNumber = tab.dataset.heatTab;

        group.querySelectorAll('[data-heat-tab]').forEach(function (other) {
            other.setAttribute('aria-selected', other === tab ? 'true' : 'false');
        });

        group.querySelectorAll('[data-heat-panel]').forEach(function (panel) {
            panel.hidden = panel.dataset.heatPanel !== heatNumber;
        });
    }

    document.addEventListener('click', function (event) {
        const tab = event.target.closest('[data-heat-tab]');
        if (tab) activate(tab);
    });
})();
