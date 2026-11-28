(function () {
    setupCustomerField();
    setupAddItem();

    function setupCustomerField() {
        const paymentMethod = document.getElementById("id_payment_method");
        const customerField = document.getElementById("customer-field");
        const customerSelect = document.getElementById("id_customer");

        if (!paymentMethod || !customerField || !customerSelect) {
            return;
        }

        function syncCustomerField() {
            const isCredit = paymentMethod.value === "credit";
            customerField.hidden = !isCredit;
            if (!isCredit) {
                customerSelect.value = "";
            }
        }

        paymentMethod.addEventListener("change", syncCustomerField);
        syncCustomerField();
    }

    function setupAddItem() {
        const addButton = document.getElementById("add-item");
        const emptyTemplate = document.getElementById("item-empty-form");
        const tbody = document.getElementById("sale-items-body");
        const totalForms = document.getElementById("id_items-TOTAL_FORMS");
        const maxForms = document.getElementById("id_items-MAX_NUM_FORMS");

        if (!addButton || !emptyTemplate || !tbody || !totalForms) {
            return;
        }

        addButton.addEventListener("click", function () {
            const index = parseInt(totalForms.value, 10);
            const max = maxForms ? parseInt(maxForms.value, 10) : 1000;

            if (index >= max) {
                return;
            }

            const html = emptyTemplate.innerHTML.replaceAll("__prefix__", index);
            const wrapper = document.createElement("tbody");
            wrapper.innerHTML = html.trim();

            tbody.appendChild(wrapper.firstElementChild);
            totalForms.value = index + 1;
        });
    }
})();
