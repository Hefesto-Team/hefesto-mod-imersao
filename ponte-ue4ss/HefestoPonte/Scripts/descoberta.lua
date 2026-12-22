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

Descoberta.PADRAO = {
    teto_ms = 1, intervalo_ms = 250, prazo_ms = 10 * 60 * 1000, janela_ms = 2000,
    parar_com_a_vida = 3, teto_de_candidatos = 6000, teto_de_itens = 8, profundidade = 2,
    saltos = 2,
    sinais = {"hit", "damage", "hurt"}, sinais_de_fora = {"deal", "multihit", "hitpoint"},
    estruturas_de_fora = {},
}

local NUMERO_DE_VIDA = {f32 = true, f64 = true, i8 = true, i16 = true, i32 = true, i64 = true,
                        u16 = true, u32 = true, u64 = true}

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
    return numero and string.format("0x%X", numero) or nil
end

local function nome_de(coisa)
    local ok, nome = pcall(function() return coisa:GetFName():ToString() end)
    return ok and nome or nil
end

local function chamar(coisa, metodo)
    local ok, valor = pcall(function() return coisa[metodo](coisa) end)
    if ok then
        return valor
    end
    return nil
end

local function descrever(propriedade)
    local classe = nome_de(chamar(propriedade, "GetClass"))
    local d = {nome = nome_de(propriedade), classe = classe,
               desloc = chamar(propriedade, "GetOffset_Internal")}
    if classe == "BoolProperty" then
        local mascara = chamar(propriedade, "GetFieldMask")
        if mascara and mascara ~= 255 then
            d.mascara = mascara
        end
    elseif classe == "StructProperty" then
        local estrutura = chamar(propriedade, "GetStruct")
        d.estrutura = Leitura.vivo(estrutura) and estrutura or nil
    elseif classe == "ArrayProperty" then
        local interno = chamar(propriedade, "GetInner")
        d.interno = interno and descrever(interno) or nil
    elseif classe == "MapProperty" then
        local valor = chamar(propriedade, "GetValueProp")
        d.interno = valor and descrever(valor) or nil
    end
    return d
end

function Descoberta.propriedades_do_tipo(tipo)
    local lista, atual = {}, tipo
    while Leitura.vivo(atual) do
        pcall(function()
            atual:ForEachProperty(function(propriedade)
                local ok, d = pcall(descrever, propriedade)
                if ok and d.nome then
                    lista[#lista + 1] = d
                end
            end)
        end)
        atual = chamar(atual, "GetSuperStruct")
    end
    return lista
end

function Descoberta.propriedades(objeto)
    return Descoberta.propriedades_do_tipo(chamar(objeto, "GetClass"))
end

function Descoberta.deslocamento(objeto, campo)
    for _, d in ipairs(Descoberta.propriedades(objeto)) do
        if d.nome == campo then
            return d.desloc
        end
    end
    return nil
end

local function desembrulhar(valor)
    local ok, dentro = pcall(function() return valor:get() end)
    if ok then
        return dentro
    end
    return valor
end

local function enesimo(mapa, passo)
    local achado, n = nil, 0
    mapa:ForEach(function(_, valor)
        n = n + 1
        if n == passo.n then
            achado = valor
        end
    end)
    return desembrulhar(achado)
end

local function seguir(raiz, passos)
    local atual = raiz
    for _, passo in ipairs(passos) do
        if not Leitura.vivo(atual) then
            return nil
        end
        local ok, proximo = pcall(type(passo) == "table" and enesimo or Leitura.indice, atual,
                                  passo)
        if not ok then
            return nil
        end
        atual = proximo
    end
    return atual
end

function Descoberta.ler(raiz, passos)
    local atual = seguir(raiz, passos)
    if type(atual) == "boolean" then
        return atual and 1 or 0
    end
    if type(atual) == "number" then
        return atual
    end
    return nil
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

local function caminho_lua(antes, passos)
    local partes = {}
    for _, lista in ipairs({antes, passos}) do
        for _, passo in ipairs(lista) do
            if type(passo) == "number" then
                partes[#partes + 1] = tostring(passo)
            elseif type(passo) == "string" then
                partes[#partes + 1] = "'" .. passo .. "'"
            else
                return nil
            end
        end
    end
    return "{" .. table.concat(partes, ", ") .. "}"
end

local function com(passos, mais)
    local copia = {table.unpack(passos)}
    copia[#copia + 1] = mais
    return copia
end

function Descoberta.nova(arquivo, padroes, relogio, todos, opcoes)
    local self = setmetatable({arquivo = arquivo, padroes = padroes, relogio = relogio,
                               todos = todos, candidatos = {}, pendentes = {}, personagem = nil,
                               mundo = nil, evento = 0, dano_ate = -math.huge, duracao = 0},
                              Descoberta)
    for chave, valor in pairs(Descoberta.PADRAO) do
        self[chave] = valor
    end
    for chave, valor in pairs(opcoes or {}) do
        self[chave] = valor
    end
    self.fora, self.trilhas = {}, {}
    for _, nome in ipairs(self.estruturas_de_fora) do
        self.fora[nome] = true
    end
    return self
end

function Descoberta:anotar(tabela)
    tabela.t = math.floor(self.relogio())
    self.arquivo:write(Descoberta.json(tabela), "\n")
end

function Descoberta:_erro(onde, erro)
    local texto = tostring(erro)
    local chave = tostring(onde) .. "|" .. texto
    if chave == self.erro_anotado then
        return
    end
    self.erro_anotado = chave
    self:anotar({tipo = "erro", onde = onde, erro = texto})
end

function Descoberta:_folego()
    if self.relogio() - self.inicio >= self.teto_ms then
        coroutine.yield()
    end
end

function Descoberta:_linha_de_campo(c)
    local linha = {tipo = "campo", dono = c.dono, campo = c.campo, tipo_valor = c.tipo_valor,
                   desloc = hexa(c.desloc), comp_desloc = hexa(c.comp_desloc),
                   mascara = c.mascara, valor = c.ultimo}
    if not c.desloc then
        linha.por_ponteiro = true
    end
    self:anotar(linha)
end

function Descoberta:_trilha(dono, campo)
    local guid = campo:match("_(%x+)$")
    if not guid or #guid ~= 32 then
        return false
    end
    for nome in pairs(self.trilhas[dono] or {}) do
        if campo:sub(1, #nome + 1) == nome .. "_" and #campo > #nome + 34 then
            return true
        end
    end
    return false
end

function Descoberta:_achar_trilhas(objeto, dono, propriedades)
    local nomes = {}
    for _, d in ipairs(propriedades) do
        if d.classe == "ObjectProperty" then
            local ok, valor = pcall(function() return objeto[d.nome] end)
            local linha_do_tempo = ok and Leitura.vivo(valor) and select(2, pcall(function()
                return valor:IsA("/Script/Engine.TimelineComponent")
            end))
            if linha_do_tempo == true then
                nomes[d.nome] = true
            end
        end
    end
    self.trilhas[dono] = nomes
end

function Descoberta:_candidato(c)
    if #self.candidatos >= self.teto_de_candidatos then
        return
    end
    local caminho = c.dono .. "." .. c.campo
    c.anotado = self.todos or bate(c.campo, self.padroes)
    c.sinal = bate(caminho, self.sinais) and not bate(caminho, self.sinais_de_fora)
    c.vida = NUMERO_DE_VIDA[c.tipo_valor] == true and not c.sinal
        and not self:_trilha(c.dono, c.campo)
    if not (c.anotado or c.sinal or c.vida) then
        return
    end
    if c.origem and not c.origem.rasa then
        c.desloc = nil
    end
    c.ultimo = Descoberta.ler(c.raiz, c.passos)
    if c.anotado then
        self:_linha_de_campo(c)
    end
    self.candidatos[#self.candidatos + 1] = c
end

function Descoberta:_conteiner(base, d, conteiner, itens, aberto)
    self:anotar({tipo = "conteiner", dono = base.dono, campo = base.campo, conteiner = conteiner,
                 classe = d.estrutura and chamar(d.estrutura, "GetFullName") or d.classe,
                 desloc = hexa(base.desloc), comp_desloc = hexa(base.comp_desloc),
                 itens = itens, aberto = aberto})
end

function Descoberta:_itens(base, d, conteiner, nivel)
    local interno = d.interno
    local folha = interno and Descoberta.TIPOS[interno.classe]
    local estrutura = interno and interno.classe == "StructProperty" and interno.estrutura
    local objetos = interno and interno.classe == "ObjectProperty" and conteiner == "arranjo"
    if objetos then
        if base.origem.saltos >= self.saltos then
            return
        end
    elseif (interno and not (folha or estrutura)) or (estrutura and self.fora[nome_de(estrutura)]) then
        return
    end
    local valor = seguir(base.raiz, base.passos)
    local n
    if conteiner == "arranjo" then
        n = chamar(valor, "GetArrayNum")
    else
        local ok = pcall(function()
            local contados = 0
            valor:ForEach(function() contados = contados + 1 end)
            n = contados
        end)
        n = ok and n or nil
    end
    local aberto = n ~= nil and (folha ~= nil or estrutura ~= nil or objetos == true)
    self:_conteiner(base, d, conteiner, n, aberto)
    if not aberto then
        return
    end
    local filhos = estrutura and Descoberta.propriedades_do_tipo(estrutura) or {}
    for i = 1, math.min(n, self.teto_de_itens) do
        local passo = conteiner == "arranjo" and i or {n = i}
        local rotulo = conteiner == "arranjo" and ("[" .. i .. "]") or ("{" .. i .. "}")
        local item = {raiz = base.raiz, dono = base.dono, comp_desloc = base.comp_desloc,
                      passos = com(base.passos, passo), campo = base.campo .. rotulo,
                      origem = base.origem}
        if objetos then
            self.fila[#self.fila + 1] = item
        elseif folha then
            self:_candidato({raiz = item.raiz, dono = item.dono, campo = item.campo,
                             passos = item.passos, tipo_valor = folha,
                             comp_desloc = item.comp_desloc, origem = item.origem})
        else
            for _, filho in ipairs(filhos) do
                self:_entrada({raiz = item.raiz, dono = item.dono, comp_desloc = item.comp_desloc,
                               passos = com(item.passos, filho.nome), origem = item.origem,
                               campo = item.campo .. "." .. filho.nome}, filho, nivel + 1)
            end
        end
        self:_folego()
    end
end

function Descoberta:_entrada(base, d, nivel)
    local tipo = Descoberta.TIPOS[d.classe]
    if tipo then
        self:_candidato({raiz = base.raiz, dono = base.dono, campo = base.campo,
                         passos = base.passos, tipo_valor = tipo, mascara = d.mascara,
                         desloc = base.desloc, comp_desloc = base.comp_desloc,
                         origem = base.origem})
        return
    end
    if d.classe == "ObjectProperty" then
        if nivel == 1 and base.origem.saltos < self.saltos then
            self.fila[#self.fila + 1] = base
        end
        return
    end
    if nivel > self.profundidade then
        return
    end
    if d.classe == "StructProperty" and d.estrutura then
        if self.fora[nome_de(d.estrutura)] then
            return
        end
        local filhos = Descoberta.propriedades_do_tipo(d.estrutura)
        self:_conteiner(base, d, "estrutura", #filhos, true)
        for _, filho in ipairs(filhos) do
            self:_entrada({raiz = base.raiz, dono = base.dono, comp_desloc = base.comp_desloc,
                           passos = com(base.passos, filho.nome), origem = base.origem,
                           campo = base.campo .. "." .. filho.nome,
                           desloc = base.desloc and filho.desloc and base.desloc + filho.desloc},
                          filho, nivel + 1)
            self:_folego()
        end
    elseif d.classe == "ArrayProperty" then
        self:_itens(base, d, "arranjo", nivel)
    elseif d.classe == "MapProperty" then
        self:_itens(base, d, "mapa", nivel)
    end
end

function Descoberta:_objeto(objeto, origem)
    local dono = origem.dono
    local propriedades = Descoberta.propriedades(objeto)
    self:_achar_trilhas(objeto, dono, propriedades)
    for _, d in ipairs(propriedades) do
        if not Leitura.vivo(objeto) then
            return false
        end
        self.onde = dono .. "." .. d.nome
        local ok, erro = pcall(self._entrada, self, {raiz = objeto, dono = dono, campo = d.nome,
                                                     passos = {d.nome}, desloc = d.desloc,
                                                     comp_desloc = origem.comp_desloc,
                                                     origem = origem}, d, 1)
        if not ok then
            self:_erro(self.onde, erro)
        end
        self:_folego()
    end
    return true
end

local function e_um(objeto, classe)
    local ok, sim = pcall(function() return objeto:IsA(classe) end)
    return ok and sim == true
end

function Descoberta:_do_mundo(objeto)
    if e_um(objeto, "/Script/Engine.Actor") then
        return true
    end
    local ok, mundo = pcall(function() return objeto:GetWorld() end)
    return ok and Leitura.vivo(mundo) and hexa(chamar(mundo, "GetAddress")) == self.mundo
end

function Descoberta:_seguir_objeto(base)
    local valor = seguir(base.raiz, base.passos)
    if not Leitura.vivo(valor) then
        return
    end
    local endereco = chamar(valor, "GetAddress")
    if endereco == nil or self.visitados[endereco] then
        return
    end
    local componente = e_um(valor, "/Script/Engine.ActorComponent")
    if not (componente or self:_do_mundo(valor)) then
        return
    end
    self.visitados[endereco] = true
    local pai = base.origem
    local saltos = pai.saltos + 1
    local rasa = componente and saltos == 1 and base.desloc ~= nil
    local dono = rasa and ("comp:" .. base.campo) or (pai.dono .. "." .. base.campo)
    local caminho = {table.unpack(pai.caminho)}
    for _, passo in ipairs(base.passos) do
        caminho[#caminho + 1] = passo
    end
    self:anotar({tipo = componente and "componente" or "objeto", dono = dono, campo = base.campo,
                 desloc = hexa(base.desloc), endereco = hexa(endereco), saltos = saltos,
                 classe = chamar(chamar(valor, "GetClass"), "GetFullName")})
    self:_objeto(valor, {dono = dono, caminho = caminho, saltos = saltos, rasa = rasa,
                         comp_desloc = rasa and base.desloc or nil})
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
    local instancia = mundo and Leitura.vivo(mundo) and mundo.OwningGameInstance or nil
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

function Descoberta:_comecar(personagem, controle, achar, endereco)
    self.personagem = nil
    self.candidatos, self.pendentes, self.fila = {}, {}, {}
    self.visitados = {[endereco] = true}
    self.onde = "personagem"
    self:anotar({tipo = "personagem", endereco = hexa(endereco),
                 classe = chamar(chamar(personagem, "GetClass"), "GetFullName")})
    local ok, erro = pcall(self._motor, self, personagem, controle, achar)
    if not ok then
        self:_erro("motor", erro)
    end
    local mundo = chamar(personagem, "GetWorld")
    local do_mundo = mundo and chamar(mundo, "GetAddress")
    if do_mundo then
        self.visitados[do_mundo] = true
    end
    if not self:_objeto(personagem, {dono = "pawn", caminho = {}, saltos = 0, rasa = true}) then
        return
    end
    local i = 1
    while i <= #self.fila do
        local base = self.fila[i]
        i = i + 1
        self.onde = base.origem.dono .. "." .. base.campo
        local ok, erro = pcall(self._seguir_objeto, self, base)
        if not ok then
            self:_erro(self.onde, erro)
        end
        if not Leitura.vivo(personagem) then
            return
        end
        self:_folego()
    end
    self.fila = {}
    self.personagem = endereco
end

function Descoberta:_janela()
    return math.max(self.janela_ms, 2 * self.duracao)
end

function Descoberta:_contar(c, de, para)
    if c.evento == self.evento then
        return
    end
    c.evento = self.evento
    c.vezes = (c.vezes or 0) + 1
    if c.vezes == 1 and not c.anotado then
        self:_linha_de_campo(c)
    end
    self:anotar({tipo = "vida", dono = c.dono, campo = c.campo, caminho = c.dono .. "." .. c.campo,
                 tipo_valor = c.tipo_valor, desloc = hexa(c.desloc),
                 comp_desloc = hexa(c.comp_desloc), de = de, para = para, sinal = self.sinal,
                 vezes = c.vezes, sem_dano = c.sem_dano or 0,
                 caminho_do_mapa = caminho_lua(c.origem and c.origem.caminho or {}, c.passos)})
    c.firme = {de = de, ate = self.relogio() + self:_janela()}
end

function Descoberta:_firmar(c, valor, agora)
    if valor ~= nil and valor >= c.firme.de then
        c.firme = nil
        c.vezes = c.vezes - 1
        self:anotar({tipo = "voltou", dono = c.dono, campo = c.campo,
                     caminho = c.dono .. "." .. c.campo, de = valor, vezes = c.vezes})
    elseif agora > c.firme.ate then
        c.firme = nil
        if c.vezes >= self.parar_com_a_vida and (c.sem_dano or 0) == 0 then
            self.achada = c
        end
    end
end

function Descoberta:_dano(agora, c)
    if agora > self.dano_ate then
        self.evento = self.evento + 1
        self.sinal = c.dono .. ":" .. c.campo
    end
    self.dano_ate = agora + self:_janela()
    for _, p in ipairs(self.pendentes) do
        if p.pendente and agora - p.pendente.em <= self:_janela() then
            self:_contar(p, p.pendente.de, p.pendente.para)
            p.pendente = nil
        end
    end
end

function Descoberta:_queda(agora, c, de, para)
    if agora <= self.dano_ate then
        self:_contar(c, de, para)
    else
        c.pendente = {de = de, para = para, em = agora}
        self.pendentes[#self.pendentes + 1] = c
    end
end

function Descoberta:_vencer_pendentes(agora)
    local ficam = {}
    for _, p in ipairs(self.pendentes) do
        if p.pendente and agora - p.pendente.em > self:_janela() then
            p.sem_dano = (p.sem_dano or 0) + 1
            p.pendente = nil
        elseif p.pendente then
            ficam[#ficam + 1] = p
        end
    end
    self.pendentes = ficam
end

function Descoberta:_rodada()
    for _, c in ipairs(self.candidatos) do
        local valor = Descoberta.ler(c.raiz, c.passos)
        local agora = self.relogio()
        if c.firme then
            self:_firmar(c, valor, agora)
        end
        if valor ~= c.ultimo then
            local antes = c.ultimo
            c.ultimo = valor
            if c.anotado then
                self:anotar({tipo = "mudou", dono = c.dono, campo = c.campo, valor = valor})
            end
            if c.sinal then
                self:_dano(agora, c)
            end
            if c.vida and antes and valor and valor > antes then
                c.subiu = agora
            elseif c.vida and antes and valor and valor < antes
                    and not (c.subiu and agora - c.subiu <= self:_janela()) then
                self:_queda(agora, c, antes, valor)
            end
        end
        self:_folego()
    end
    self:_vencer_pendentes(self.relogio())
end

function Descoberta:_volta(achar)
    local comeco = self.relogio()
    self.onde = "volta"
    local personagem, controle = Leitura.personagem(achar)
    if not personagem then
        return
    end
    local endereco = personagem:GetAddress()
    if endereco ~= self.personagem then
        self:_comecar(personagem, controle, achar, endereco)
    else
        self:_mundo(personagem)
        self:_rodada()
    end
    self.duracao = self.relogio() - comeco
    self.arquivo:flush()
end

function Descoberta:encerrar(motivo, extra)
    if self.fim then
        return
    end
    self.fim = motivo
    local linha = {tipo = "fim", motivo = motivo}
    for chave, valor in pairs(extra or {}) do
        linha[chave] = valor
    end
    self:anotar(linha)
    self.arquivo:flush()
    pcall(function() self.arquivo:close() end)
    self.rotina = nil
end

function Descoberta:passo(achar)
    if self.fim then
        return false
    end
    local agora = self.relogio()
    self.comeco = self.comeco or agora
    if agora - self.comeco >= self.prazo_ms then
        self:encerrar("prazo")
        return false
    end
    if not self.rotina then
        if self.proxima and agora < self.proxima then
            return true
        end
        self.rotina = coroutine.create(function() self:_volta(achar) end)
    end
    self.inicio = agora
    local ok, erro = coroutine.resume(self.rotina)
    if not ok then
        self.rotina = nil
        self.proxima = agora + self.intervalo_ms
        self:_erro(self.onde, erro)
        self.arquivo:flush()
        error(erro, 0)
    end
    if coroutine.status(self.rotina) == "dead" then
        self.rotina = nil
        self.proxima = agora + self.intervalo_ms
    end
    if self.achada then
        local c = self.achada
        self:encerrar("vida", {caminho = c.dono .. "." .. c.campo, vezes = c.vezes})
        return false
    end
    return true
end

return Descoberta
