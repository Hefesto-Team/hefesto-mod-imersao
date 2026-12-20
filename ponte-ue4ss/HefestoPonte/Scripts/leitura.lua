local Leitura = {}
Leitura.__index = Leitura

local function vivo(objeto)
    if objeto == nil then
        return false
    end
    local tipo = type(objeto)
    if tipo ~= "userdata" and tipo ~= "table" then
        return false
    end
    local ok, valido = pcall(function() return objeto:IsValid() end)
    return ok and valido == true
end
Leitura.vivo = vivo

function Leitura.indice(atual, passo)
    if type(passo) == "number" then
        local ok, n = pcall(function() return atual:GetArrayNum() end)
        if not ok or type(n) ~= "number" or passo < 1 or passo > n or passo % 1 ~= 0 then
            error("fora do arranjo: " .. tostring(passo), 0)
        end
    end
    return atual[passo]
end

function Leitura.personagem(achar)
    local ok, controle = pcall(achar, "PlayerController")
    if not ok or not vivo(controle) then
        return nil
    end
    for _, campo in ipairs({"AcknowledgedPawn", "Pawn"}) do
        local lido, pawn = pcall(function() return controle[campo] end)
        if lido and vivo(pawn) then
            return pawn, controle
        end
    end
    return nil, controle
end

function Leitura.lembrar(achar, relogio, procurar_de_novo_ms, renovar_ms)
    local guardados, quando = {}, {}
    return function(nome)
        local agora = relogio()
        local guardado = guardados[nome]
        local idade = quando[nome] and agora - quando[nome] or math.huge
        if vivo(guardado) and idade < renovar_ms then
            return guardado
        end
        if not vivo(guardado) and idade < procurar_de_novo_ms then
            return nil
        end
        quando[nome] = agora
        local ok, achado = pcall(achar, nome)
        guardados[nome] = ok and vivo(achado) and achado or nil
        return guardados[nome]
    end
end

function Leitura.valor(objeto, caminho)
    local atual = objeto
    for i, nome in ipairs(caminho) do
        if not vivo(atual) then
            return nil
        end
        local ok, proximo = pcall(Leitura.indice, atual, nome)
        if not ok then
            return nil
        end
        atual = proximo
        if i < #caminho and not vivo(atual) then
            return nil
        end
    end
    if type(atual) == "boolean" then
        return atual and 1 or 0
    end
    if type(atual) == "number" then
        return atual
    end
    return nil
end

function Leitura.nova(jogo, relogio)
    return setmetatable({jogo = jogo, relogio = relogio, campos = {}, pulsos = {},
                         enganchados = {}, recusados = {}}, Leitura)
end

function Leitura:enganchar(registrar)
    for _, gancho in ipairs(self.jogo.ganchos or {}) do
        if not self.enganchados[gancho.funcao] then
            local ok = pcall(registrar, gancho.funcao, function()
                self.pulsos[gancho.sinal] = self.relogio() + (gancho.pulso_ms or 150)
            end)
            if ok then
                self.enganchados[gancho.funcao] = true
                self.recusados[gancho.funcao] = nil
            else
                self.recusados[gancho.funcao] = true
            end
        end
    end
end

function Leitura:ler(personagem)
    for _, campo in ipairs(self.jogo.campos or {}) do
        self.campos[campo.sinal] = personagem and Leitura.valor(personagem, campo.caminho) or nil
    end
end

function Leitura:valores()
    local agora = self.relogio()
    local saida = {}
    for sinal, valor in pairs(self.campos) do
        saida[sinal] = valor
    end
    for _, gancho in ipairs(self.jogo.ganchos or {}) do
        local ate = self.pulsos[gancho.sinal]
        saida[gancho.sinal] = (ate and agora < ate) and 1 or 0
    end
    return saida
end

return Leitura
