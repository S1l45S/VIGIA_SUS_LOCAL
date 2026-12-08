(function () {
    "use strict";

    var form = document.getElementById("form-cadastro");
    if (!form) {
        return;
    }

    var resumoErro = document.getElementById("cadastro-resumo-erro");
    var listaErros = document.getElementById("cadastro-lista-erros");
    var caixaSucesso = document.getElementById("cadastro-sucesso");
    var btnNovoCadastro = document.getElementById("btn-novo-cadastro");

    var campoNome = document.getElementById("id_nome_completo");
    var campoEmail = document.getElementById("id_email");
    var campoPerfil = document.getElementById("id_perfil");
    var campoMunicipio = document.getElementById("id_municipio");
    var campoUsername = document.getElementById("id_username");
    var campoSenha = document.getElementById("id_password");
    var campoConfirmacao = document.getElementById("id_password_confirm");
    var campoTermos = document.getElementById("id_aceite_termos");

    var regrasElementos = {
        tamanho: document.querySelector('[data-regra="tamanho"]'),
        letra: document.querySelector('[data-regra="letra"]'),
        numero: document.querySelector('[data-regra="numero"]'),
        igual: document.querySelector('[data-regra="igual"]')
    };

    function atualizarRequisitosSenha() {
        var senha = campoSenha ? campoSenha.value : "";
        var confirmacao = campoConfirmacao ? campoConfirmacao.value : "";

        var estado = {
            tamanho: senha.length >= 8,
            letra: /[A-Za-zÀ-ÿ]/.test(senha),
            numero: /\d/.test(senha),
            igual: senha.length > 0 && senha === confirmacao
        };

        Object.keys(regrasElementos).forEach(function (chave) {
            var item = regrasElementos[chave];
            if (item) {
                item.setAttribute("data-atendido", estado[chave] ? "true" : "false");
            }
        });

        return estado;
    }

    function configurarBotoesSenha() {
        var botoes = form.querySelectorAll(".alternar-senha");
        botoes.forEach(function (botao) {
            botao.addEventListener("click", function () {
                var alvoId = botao.getAttribute("data-alvo");
                var input = alvoId ? document.getElementById(alvoId) : null;
                if (!input) {
                    return;
                }

                var mostrar = input.type === "password";
                input.type = mostrar ? "text" : "password";
                botao.textContent = mostrar ? "Ocultar" : "Mostrar";
                botao.setAttribute("aria-pressed", mostrar ? "true" : "false");
                botao.setAttribute(
                    "aria-label",
                    mostrar ? "Ocultar senha" : "Mostrar senha"
                );
            });
        });
    }

    function limparErros() {
        if (resumoErro) {
            resumoErro.hidden = true;
        }
        if (listaErros) {
            listaErros.textContent = "";
        }

        var campos = [
            campoNome,
            campoEmail,
            campoPerfil,
            campoMunicipio,
            campoUsername,
            campoSenha,
            campoConfirmacao,
            campoTermos
        ];

        campos.forEach(function (campo) {
            if (!campo) {
                return;
            }
            campo.removeAttribute("aria-invalid");
            var erroEl = document.getElementById("erro_" + campo.name);
            if (erroEl) {
                erroEl.textContent = "";
                erroEl.hidden = true;
            }
        });
    }

    function registrarErro(erros, campo, mensagem) {
        if (!campo) {
            return;
        }
        erros.push({ campo: campo, mensagem: mensagem });
        campo.setAttribute("aria-invalid", "true");

        var erroEl = document.getElementById("erro_" + campo.name);
        if (erroEl) {
            erroEl.textContent = mensagem;
            erroEl.hidden = false;
        }
    }

    function validarFormulario() {
        var erros = [];
        var nome = campoNome.value.trim();
        var email = campoEmail.value.trim();
        var perfil = campoPerfil.value;
        var municipio = campoMunicipio.value.trim();
        var username = campoUsername.value.trim();
        var senha = campoSenha.value;
        var confirmacao = campoConfirmacao.value;
        var requisitos = atualizarRequisitosSenha();

        if (nome.length < 3) {
            registrarErro(erros, campoNome, "Informe o nome completo (mínimo de 3 caracteres).");
        }
        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            registrarErro(erros, campoEmail, "Informe um e-mail institucional válido.");
        }
        if (!perfil) {
            registrarErro(erros, campoPerfil, "Selecione o perfil de atuação.");
        }
        if (municipio.length < 2) {
            registrarErro(erros, campoMunicipio, "Informe o município ou secretaria de saúde.");
        }
        if (!/^[a-zA-Z0-9._-]{3,}$/.test(username)) {
            registrarErro(
                erros,
                campoUsername,
                "O nome de usuário deve ter ao menos 3 caracteres (letras, números, ponto, hífen ou sublinhado)."
            );
        }
        if (!requisitos.tamanho || !requisitos.letra || !requisitos.numero) {
            registrarErro(
                erros,
                campoSenha,
                "A senha deve ter ao menos 8 caracteres, incluindo letra e número."
            );
        }
        if (!confirmacao || senha !== confirmacao) {
            registrarErro(erros, campoConfirmacao, "A confirmação de senha não coincide com a senha.");
        }
        if (!campoTermos.checked) {
            registrarErro(erros, campoTermos, "É necessário aceitar o termo de responsabilidade.");
        }

        return erros;
    }

    function preencherResumoSucesso() {
        var perfilSelecionado = campoPerfil.options[campoPerfil.selectedIndex];
        var mapaResumo = {
            "resumo-nome": campoNome.value.trim(),
            "resumo-email": campoEmail.value.trim(),
            "resumo-perfil": perfilSelecionado ? perfilSelecionado.text : campoPerfil.value,
            "resumo-municipio": campoMunicipio.value.trim(),
            "resumo-username": campoUsername.value.trim()
        };

        Object.keys(mapaResumo).forEach(function (id) {
            var el = document.getElementById(id);
            if (el) {
                el.textContent = mapaResumo[id];
            }
        });
    }

    configurarBotoesSenha();

    if (campoSenha) {
        campoSenha.addEventListener("input", atualizarRequisitosSenha);
    }
    if (campoConfirmacao) {
        campoConfirmacao.addEventListener("input", atualizarRequisitosSenha);
    }

    form.addEventListener("submit", function (evento) {
        evento.preventDefault();
        limparErros();

        if (caixaSucesso) {
            caixaSucesso.hidden = true;
        }

        var erros = validarFormulario();
        if (erros.length > 0) {
            if (listaErros && resumoErro) {
                erros.forEach(function (erro) {
                    var li = document.createElement("li");
                    li.textContent = erro.mensagem;
                    listaErros.appendChild(li);
                });
                resumoErro.hidden = false;
            }
            erros[0].campo.focus();
            return;
        }

        preencherResumoSucesso();
        form.hidden = true;
        if (caixaSucesso) {
            caixaSucesso.hidden = false;
            caixaSucesso.focus();
        }
    });

    if (btnNovoCadastro) {
        btnNovoCadastro.addEventListener("click", function () {
            form.reset();
            limparErros();
            atualizarRequisitosSenha();
            if (caixaSucesso) {
                caixaSucesso.hidden = true;
            }
            form.hidden = false;
            if (campoNome) {
                campoNome.focus();
            }
        });
    }

    atualizarRequisitosSenha();
})();
