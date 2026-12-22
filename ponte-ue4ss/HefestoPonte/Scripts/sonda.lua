local Descoberta = require("descoberta")
local Leitura = require("leitura")

local Sonda = {}
Sonda.__index = Sonda

Sonda.PADRAO = {de = 0, ate = 5, intervalo_ms = 500, prazo_ms = 10 * 60 * 1000}

function Sonda.caminho(temp, appid, separador)
    return temp .. (separador or "\\") .. "hefesto-ponte-sonda-" .. appid .. ".jsonl"
end

function Sonda.nova(arquivo, pedido, achar, relogio, opcoes, todos)
    local self = setmetatable({arquivo = arquivo, classe = pedido.classe, funcao = pedido.funcao,
                               saida = pedido.saida, relogio = relogio, vistos = {},
                               endereco = false, todos = todos},
                              Sonda)
    for chave, valor in pairs(Sonda.PADRAO) do
        self[chave] = valor
    end
    for chave, valor in pairs(opcoes or {}) do
        self[chave] = valor
    end
    self.achar = Leitura.lembrar(achar, relogio, 1000, 5000)
    return self
end

function Sonda:anotar(linha)
    linha.t = math.floor(self.relogio())
    self.arquivo:write(Descoberta.json(linha), "\n")
end

local function simples(valor)
    local ok, dentro = pcall(function() return valor:get() end)
    if ok and dentro ~= nil then
        valor = dentro
    end
    local tipo = type(valor)
    if tipo == "number" or tipo == "boolean" or tipo == "string" then
        return valor, tipo
    end
    return nil, tipo
end

function Sonda:_chamar(objeto, indice, com_tabela)
    local linha = {tipo = "sonda", indice = indice, forma = com_tabela and "tabela" or "direta"}
    local fora = {}
    local ok, retorno = pcall(function()
        if com_tabela then
            return objeto[self.funcao](objeto, indice, fora)
        end
        return objeto[self.funcao](objeto, indice)
    end)
    if not ok then
        linha.erro = tostring(retorno)
        return linha
    end
    linha.retorno, linha.tipo_retorno = simples(retorno)
    if com_tabela then
        for chave, valor in pairs(fora) do
            if type(chave) == "string" then
                linha["fora_" .. chave] = (simples(valor))
            end
        end
        if self.saida then
            linha.saida = (simples(fora[self.saida]))
        end
    end
    return linha
end

local function assinatura(linha)
    local copia = {}
    for chave, valor in pairs(linha) do
        if chave ~= "t" then
            copia[chave] = valor
        end
    end
    return Descoberta.json(copia)
end

function Sonda:_ler(objeto)
    for indice = self.de, self.ate do
        for _, com_tabela in ipairs({false, true}) do
            local linha = self:_chamar(objeto, indice, com_tabela)
            local chave = indice .. linha.forma
            local marca = assinatura(linha)
            if self.vistos[chave] ~= marca then
                self.vistos[chave] = marca
                self:anotar(linha)
            end
        end
    end
end

local function endereco_de(objeto)
    local ok, endereco = pcall(function() return objeto:GetAddress() end)
    return ok and endereco or nil
end

function Sonda:_do_personagem()
    local personagem = Leitura.personagem(self.achar)
    if not personagem then
        return nil
    end
    local dono = endereco_de(personagem)
    if Leitura.vivo(self.objeto) and self.dono == dono then
        return self.objeto
    end
    local agora = self.relogio()
    if not self.todos or (self.procurado_em and agora - self.procurado_em < 1000) then
        return nil
    end
    self.procurado_em = agora
    local ok, lista = pcall(self.todos, self.classe)
    for _, objeto in ipairs(ok and type(lista) == "table" and lista or {}) do
        local fora = Leitura.vivo(objeto) and select(2, pcall(function() return objeto:GetOuter() end))
        if Leitura.vivo(fora) and endereco_de(fora) == dono then
            self.objeto, self.dono = objeto, dono
            return objeto
        end
    end
    return nil
end

function Sonda:passo()
    if self.fim then
        return false
    end
    local agora = self.relogio()
    self.comeco = self.comeco or agora
    if agora - self.comeco >= self.prazo_ms then
        self.fim = true
        self:anotar({tipo = "fim", motivo = "prazo"})
        self.arquivo:flush()
        pcall(function() self.arquivo:close() end)
        return false
    end
    if self.proxima and agora < self.proxima then
        return true
    end
    self.proxima = agora + self.intervalo_ms
    local objeto = self:_do_personagem()
    local do_personagem = objeto ~= nil
    objeto = objeto or self.achar(self.classe)
    local endereco = objeto and Leitura.vivo(objeto) and objeto:GetAddress() or nil
    if endereco ~= self.endereco then
        self.endereco = endereco
        local lido, fora = pcall(function() return objeto:GetOuter():GetFullName() end)
        self:anotar({tipo = endereco and "sonda_achou" or "sonda_sem_objeto", classe = self.classe,
                     funcao = self.funcao, do_personagem = endereco and do_personagem or nil,
                     dono = endereco and lido and type(fora) == "string" and fora or nil,
                     endereco = endereco and string.format("0x%X", endereco) or nil})
    end
    if endereco then
        self:_ler(objeto)
    end
    self.arquivo:flush()
    return true
end

return Sonda
