local Leitura = require("leitura")

local Descoberta = {}
Descoberta.__index = Descoberta

Descoberta.TIPOS = {
    FloatProperty = "f32", DoubleProperty = "f64", IntProperty = "i32", Int8Property = "i8",
    Int16Property = "i16", Int64Property = "i64", UInt16Property = "u16", UInt32Property = "u32",
    UInt64Property = "u64", ByteProperty = "u8", EnumProperty = "u8", BoolProperty = "bool",
}

Descoberta.MOTOR = {
    {classe = "World", campo = "OwningGameInstance"},
    {classe = "GameInstance", campo = "LocalPlayers"},
    {classe = "Player", campo = "PlayerController"},
    {classe = "PlayerController", campo = "AcknowledgedPawn"},
}

local ESCAPES = {['"'] = '\\"', ["\\"] = "\\\\", ["\n"] = "\\n", ["\r"] = "\\r", ["\t"] = "\\t"}

local function texto_json(texto)
    return '"' .. texto:gsub('[%c"\\]', function(c)
        return ESCAPES[c] or string.format("\\u%04x", c:byte())
    end) .. '"'
end

function Descoberta.json(tabela)
    local chaves = {}
    for chave in pairs(tabela) do
        chaves[#chaves + 1] = chave
    end
    table.sort(chaves)
    local partes = {}
    for _, chave in ipairs(chaves) do
        local valor, saida = tabela[chave], "null"
        if type(valor) == "string" then
            saida = texto_json(valor)
        elseif type(valor) == "boolean" then
            saida = valor and "true" or "false"
        elseif type(valor) == "number" and valor == valor and valor ~= math.huge
                and valor ~= -math.huge then
            saida = math.type(valor) == "integer" and tostring(valor)
                or string.format("%.6g", valor)
        end
        partes[#partes + 1] = texto_json(chave) .. ":" .. saida
    end
    return "{" .. table.concat(partes, ",") .. "}"
end

local function hexa(numero)
    return string.format("0x%X", numero)
end

local function nome_de(coisa)
    local ok, nome = pcall(function() return coisa:GetFName():ToString() end)
    return ok and nome or nil
end

local function cada_propriedade(objeto, fazer)
    local ok, classe = pcall(function() return objeto:GetClass() end)
    while ok and Leitura.vivo(classe) do
        classe:ForEachProperty(function(propriedade)
            return fazer(propriedade)
        end)
        ok, classe = pcall(function() return classe:GetSuperStruct() end)
    end
end

function Descoberta.deslocamento(objeto, campo)
    local achado
    cada_propriedade(objeto, function(propriedade)
        if nome_de(propriedade) == campo then
            achado = propriedade:GetOffset_Internal()
            return true
        end
    end)
    return achado
end

local function bate(nome, padroes)
    local baixo = nome:lower()
    for _, padrao in ipairs(padroes) do
        if baixo:find(padrao, 1, true) then
            return true
        end
    end
    return false
end

function Descoberta.nova(arquivo, padroes, relogio, todos)
    return setmetatable({arquivo = arquivo, padroes = padroes, relogio = relogio, todos = todos,
                         candidatos = {}, ultimos = {}, personagem = nil, mundo = nil},
                        Descoberta)
end

function Descoberta:anotar(tabela)
    tabela.t = math.floor(self.relogio())
    self.arquivo:write(Descoberta.json(tabela), "\n")
end

function Descoberta:_campos(objeto, dono, extra)
    cada_propriedade(objeto, function(propriedade)
        local nome = nome_de(propriedade)
        local classe = nome_de(propriedade:GetClass())
        local tipo = classe and Descoberta.TIPOS[classe]
        if nome and tipo and (self.todos or bate(nome, self.padroes)) then
            local linha = {tipo = "campo", dono = dono, campo = nome, tipo_valor = tipo,
                           desloc = hexa(propriedade:GetOffset_Internal())}
            if tipo == "bool" then
                local ok, mascara = pcall(function() return propriedade:GetFieldMask() end)
                if ok and mascara and mascara ~= 255 then
                    linha.mascara = mascara
                end
            end
            for chave, valor in pairs(extra or {}) do
                linha[chave] = valor
            end
            linha.valor = Leitura.valor(objeto, {nome})
            self:anotar(linha)
            self.candidatos[#self.candidatos + 1] = {dono = dono, objeto = objeto, campo = nome}
        end
    end)
end

function Descoberta:_componentes(personagem)
    cada_propriedade(personagem, function(propriedade)
        local nome = nome_de(propriedade)
        if nome and nome_de(propriedade:GetClass()) == "ObjectProperty" then
            local ok, valor = pcall(function() return personagem[nome] end)
            local componente = ok and Leitura.vivo(valor) and select(2, pcall(function()
                return valor:IsA("/Script/Engine.ActorComponent")
            end))
            if componente == true then
                local desloc = hexa(propriedade:GetOffset_Internal())
                self:anotar({tipo = "componente", campo = nome, desloc = desloc,
                             classe = valor:GetClass():GetFullName()})
                self:_campos(valor, "comp:" .. nome, {comp_desloc = desloc})
            end
        end
    end)
end

function Descoberta:_mundo(personagem)
    local ok, mundo = pcall(function() return personagem:GetWorld() end)
    if not ok or not Leitura.vivo(mundo) then
        return nil
    end
    local endereco = hexa(mundo:GetAddress())
    if endereco ~= self.mundo then
        self.mundo = endereco
        self:anotar({tipo = "mundo", endereco = endereco})
    end
    return mundo
end

function Descoberta:_motor(personagem, controle, achar)
    local mundo = self:_mundo(personagem)
    local ok = mundo ~= nil
    local instancia = ok and Leitura.vivo(mundo) and mundo.OwningGameInstance or nil
    local _, jogador = pcall(achar, "LocalPlayer")
    local objetos = {World = mundo, GameInstance = instancia, Player = jogador,
                     PlayerController = controle}
    for _, elo in ipairs(Descoberta.MOTOR) do
        local objeto = objetos[elo.classe]
        local desloc = Leitura.vivo(objeto) and Descoberta.deslocamento(objeto, elo.campo)
        self:anotar({tipo = "motor", classe = elo.classe, campo = elo.campo,
                     desloc = desloc and hexa(desloc) or nil})
    end
end

function Descoberta:passo(achar)
    local personagem, controle = Leitura.personagem(achar)
    if not personagem then
        return
    end
    local endereco = personagem:GetAddress()
    if endereco ~= self.personagem then
        self.personagem = endereco
        self.candidatos, self.ultimos = {}, {}
        self:anotar({tipo = "personagem", endereco = hexa(endereco),
                     classe = personagem:GetClass():GetFullName()})
        self:_motor(personagem, controle, achar)
        self:_campos(personagem, "pawn")
        self:_componentes(personagem)
        for _, candidato in ipairs(self.candidatos) do
            self.ultimos[candidato] = Leitura.valor(candidato.objeto, {candidato.campo})
        end
    else
        self:_mundo(personagem)
        for _, candidato in ipairs(self.candidatos) do
            local valor = Leitura.valor(candidato.objeto, {candidato.campo})
            if valor ~= self.ultimos[candidato] then
                self.ultimos[candidato] = valor
                self:anotar({tipo = "mudou", dono = candidato.dono, campo = candidato.campo,
                             valor = valor})
            end
        end
    end
    self.arquivo:flush()
end

return Descoberta
