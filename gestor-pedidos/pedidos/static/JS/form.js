 document.addEventListener("DOMContentLoaded", function () {
      // ========== 1. CARGAR VENDEDORES POR SUCURSAL ==========
      const sucursalSelect = document.getElementById("sucursal");
      const vendedorSelect = document.getElementById("vendedor");

      sucursalSelect.addEventListener("change", function () {
        const sucursalId = this.value;
        if (sucursalId) {
          fetch(`/api/vendedores/?sucursal=${sucursalId}`)
            .then((response) => response.json())
            .then((data) => {
              vendedorSelect.innerHTML =
                '<option value="">Seleccionar...</option>';
              data.forEach((v) => {
                vendedorSelect.innerHTML += `<option value="${v.id}">${v.nombre}</option>`;
              });
              vendedorSelect.disabled = false;
            });
        } else {
          vendedorSelect.innerHTML =
            '<option value="">Primero seleccione sucursal</option>';
          vendedorSelect.disabled = true;
        }
      });

      // ========== 2. AUTOCOMPLETADO DE CLIENTES ==========
      const clienteInput = document.getElementById("cliente_input");
      const clienteId = document.getElementById("cliente_id");
      const sugerencias = document.getElementById("sugerencias");
      let timeoutId;

      clienteInput.addEventListener("input", function () {
        clearTimeout(timeoutId);
        const query = this.value.trim();

        if (query.length < 2) {
          sugerencias.style.display = "none";
          return;
        }

        timeoutId = setTimeout(() => {
          fetch(`/api/clientes/?q=${encodeURIComponent(query)}`)
            .then((response) => response.json())
            .then((data) => {
              sugerencias.innerHTML = "";
              if (data.length > 0) {
                data.forEach((cliente) => {
                  const div = document.createElement("div");
                  div.className = "sugerencia-item";
                  div.innerHTML = `<strong>${cliente.nombre}</strong> <small class="text-muted">(${cliente.rut})</small>`;
                  div.addEventListener("click", function () {
                    clienteInput.value = cliente.nombre;
                    clienteId.value = cliente.id;
                    sugerencias.style.display = "none";
                  });
                  sugerencias.appendChild(div);
                });
                sugerencias.style.display = "block";
              } else {
                sugerencias.style.display = "none";
              }
            });
        }, 300);
      });

      // Ocultar sugerencias al hacer clic fuera
      document.addEventListener("click", function (e) {
        if (
          !clienteInput.contains(e.target) &&
          !sugerencias.contains(e.target)
        ) {
          sugerencias.style.display = "none";
        }
      });

      // ========== 3. MOSTRAR MOTIVO SI ES REPOSICIÓN ==========
      const tipoPedido = document.getElementById("tipo_pedido");
      const motivoContainer = document.getElementById("motivo_container");
      const motivoSelect = document.getElementById("motivo");

      tipoPedido.addEventListener("change", function () {
        if (this.value === "REPOSICION") {
          motivoContainer.style.display = "block";
          motivoSelect.required = true;
        } else {
          motivoContainer.style.display = "none";
          motivoSelect.required = false;
          motivoSelect.value = "";
        }
      });

      // ========== 4. MOSTRAR OPCIONES TERMOPANEL ==========
      const tipoProceso = document.getElementById("tipo_proceso");
      const termopanelContainer = document.getElementById(
        "termopanel_container",
      );

      tipoProceso.addEventListener("change", function () {
        if (this.value === "TERMOPANEL") {
          termopanelContainer.style.display = "block";
        } else {
          termopanelContainer.style.display = "none";
          document.getElementById("valvula").checked = false;
          document.getElementById("gas_argon").checked = false;
        }
      });

      // ========== 5. NOMBRE DE ARCHIVOS SELECCIONADOS ==========
      function setupFileInput(inputId, displayId) {
        const input = document.getElementById(inputId);
        const display = document.getElementById(displayId);
        if (input && display) {
          input.addEventListener("change", function () {
            if (this.files.length > 0) {
              display.textContent = `📎 ${this.files[0].name}`;
              display.style.color = "#198754";
            } else {
              display.textContent = "";
            }
          });
        }
      }

      setupFileInput("archivo_nota", "file_nota_name");
      setupFileInput("archivo_herraje", "file_herraje_name");
      setupFileInput("archivo_plano", "file_plano_name");

      // ========== MOSTRAR MÚLTIPLES PLANOS SELECCIONADOS ==========
      document
        .getElementById("archivo_plano")
        .addEventListener("change", function () {
          const lista = document.getElementById("plano_lista");
          lista.innerHTML = "";
          if (this.files.length > 0) {
            for (let i = 0; i < this.files.length; i++) {
              const div = document.createElement("div");
              div.innerHTML = `📎 ${this.files[i].name} (${(this.files[i].size / 1024).toFixed(1)} KB)`;
              div.style.color = "#198754";
              lista.appendChild(div);
            }
          }
        });

      // ========== 6. VALIDACIÓN DEL FORMULARIO ==========
      document
        .getElementById("pedidoForm")
        .addEventListener("submit", function (e) {
          // Validar que se haya seleccionado un cliente (no solo escrito)
          const clienteIdVal = clienteId.value;
          if (!clienteIdVal) {
            e.preventDefault();
            alert(
              "Por favor, seleccione un cliente de la lista de sugerencias.",
            );
            clienteInput.focus();
            return false;
          }

          // Validar que se haya seleccionado un vendedor
          if (vendedorSelect.disabled || !vendedorSelect.value) {
            e.preventDefault();
            alert("Por favor, seleccione un vendedor.");
            sucursalSelect.focus();
            return false;
          }

          // Validar archivo nota de venta
          const archivoNota = document.getElementById("archivo_nota");
          if (!archivoNota.files || archivoNota.files.length === 0) {
            e.preventDefault();
            alert("Debe subir el archivo PDF de la Nota de Venta.");
            archivoNota.focus();
            return false;
          }

          return true;
        });
    });