local aqui = (debug.getinfo(1, "S").source:match("^@?(.*[\\/])") or "./")
package.path = aqui .. "?.lua;" .. aqui .. "../HefestoPonte/Scripts/?.lua;" .. package.path

local Dubles = require("dubles")
local Caixa = require("caixa")
local Leitura = require("leitura")
local Descoberta = require("descoberta")

local provas, falhas = 0, {}

local function prova(nome, corpo)
    provas = provas + 1
    local ok, erro = pcall(corpo)
    if not ok then
        falhas[#falhas + 1] = nome .. ": " .. tostring(erro)
    end
end

local function igual(visto, esperado, contexto)
    if visto ~= esperado then
        error(string.format("%s: veio %s, esperava %s", contexto or "valor", tostring(visto),
                            tostring(esperado)), 2)
    end
end

local function linhas(texto)
    local saida = {}
    for linha in texto:gmatch("[^\n]+") do
        saida[#saida + 1] = linha
    end
    return saida
end

prova("o registro tem o número nas duas pontas e enche o tamanho fixo", function()
    local registro = Caixa.registro(7, 231, Caixa.corpo({arco_carga = 0.75, escudo = 1}))
    igual(#registro, Caixa.TAMANHO, "tamanho")
    igual(registro:match("^[^\n]*"), "HP1|7|231|arco_carga=0.75;escudo=1|7", "linha")
end)

prova("o corpo larga o nome torto, o NaN e o infinito, e ordena os nomes", function()
    local corpo = Caixa.corpo({zeta = 2, alfa = 0.5, ["Arco"] = 1, ["a-b"] = 1, nan = 0 / 0,
                               inf = math.huge, [1] = 3})
    igual(corpo, "alfa=0.5;zeta=2", "corpo")
end)

prova("a caixa escreve no começo, só quando muda, e bate a cada 250 ms", function()
    local abrir, abertos = Dubles.abridor()
    local caixa = Caixa.abrir("/tmp/caixa.txt", abrir)
    igual(abertos["/tmp/caixa.txt"].modo, "w+b", "modo")
    igual(caixa:escrever({arco_carga = 0.2}, 1000), true, "primeira")
    igual(caixa:escrever({arco_carga = 0.2}, 1100), false, "igual antes da batida")
    igual(caixa:escrever({arco_carga = 0.2}, 1250), true, "batida")
    igual(caixa:escrever({arco_carga = 0.9}, 1260), true, "mudou")
    local conteudo = abertos["/tmp/caixa.txt"].conteudo
    igual(#conteudo, Caixa.TAMANHO, "um registro só")
    igual(conteudo:match("^[^\n]*"), "HP1|3|1260|arco_carga=0.9|3", "o último")
end)

prova("a caixa recusa o registro que não cabe", function()
    local muitos = {}
    for n = 1, 64 do
        muitos[string.format("valor_com_nome_longo_%02d", n)] = 123456.789
    end
    local abrir = Dubles.abridor()
    local caixa = Caixa.abrir("/tmp/cheia.txt", abrir)
    igual(caixa:escrever(muitos, 0), false, "grande demais")
end)

local function personagem_do_kena()
    local classe_do_escudo = Dubles.classe("Class /Script/Kena.Escudo", {
        Dubles.propriedade("bShieldUp", "BoolProperty", 0x1C0, 4),
        Dubles.propriedade("ShieldHealth", "FloatProperty", 0x1C4),
    })
    local escudo = Dubles.objeto(0x2000, classe_do_escudo, {bShieldUp = false, ShieldHealth = 80},
                                 {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local classe_base = Dubles.classe("Class /Script/Engine.Pawn", {
        Dubles.propriedade("Controller", "ObjectProperty", 0x258),
    })
    local classe = Dubles.classe("BlueprintGeneratedClass /Game/BP_Kena.BP_Kena_C", {
        Dubles.propriedade("BowCharge", "FloatProperty", 0x5F0),
        Dubles.propriedade("bIsAiming", "BoolProperty", 0x5F4),
        Dubles.propriedade("WalkSpeed", "FloatProperty", 0x5F8),
        Dubles.propriedade("ShieldComponent", "ObjectProperty", 0x4A8),
    }, classe_base)
    local mundo = Dubles.objeto(0xABC000, Dubles.classe("Class /Script/Engine.World", {
        Dubles.propriedade("OwningGameInstance", "ObjectProperty", 0x180),
    }))
    local pawn = Dubles.objeto(0x1000, classe, {BowCharge = 0.0, bIsAiming = false,
                                                WalkSpeed = 600, ShieldComponent = escudo},
                               {mundo = mundo})
    mundo.OwningGameInstance = Dubles.objeto(0xC000, Dubles.classe("Class /Script/Engine.GameInstance", {
        Dubles.propriedade("LocalPlayers", "ArrayProperty", 0x38),
    }))
    return pawn, escudo, mundo
end

local function achador(pawn)
    local controle = Dubles.objeto(0xD000, Dubles.classe("Class /Script/Engine.PlayerController", {
        Dubles.propriedade("AcknowledgedPawn", "ObjectProperty", 0x2A0),
    }), {AcknowledgedPawn = pawn})
    local jogador = Dubles.objeto(0xE000, Dubles.classe("Class /Script/Engine.Player", {
        Dubles.propriedade("PlayerController", "ObjectProperty", 0x30),
    }))
    return function(nome)
        if nome == "PlayerController" then return controle end
        if nome == "LocalPlayer" then return jogador end
        return Dubles.morto()
    end, controle
end

prova("o valor segue o caminho e o booleano vira 0 ou 1", function()
    local pawn, escudo = personagem_do_kena()
    igual(Leitura.valor(pawn, {"BowCharge"}), 0.0, "carga")
    escudo.bShieldUp = true
    igual(Leitura.valor(pawn, {"ShieldComponent", "bShieldUp"}), 1, "escudo")
    igual(Leitura.valor(pawn, {"ShieldComponent", "Nada"}), nil, "campo que falta")
    igual(Leitura.valor(pawn, {"WalkSpeed", "Nada"}), nil, "número no meio do caminho")
    pawn.ShieldComponent = Dubles.morto()
    igual(Leitura.valor(pawn, {"ShieldComponent", "bShieldUp"}), nil, "componente morto")
end)

prova("o personagem vem do AcknowledgedPawn e falta sem controle", function()
    local pawn = personagem_do_kena()
    local achar = achador(pawn)
    igual(Leitura.personagem(achar), pawn, "personagem")
    igual(Leitura.personagem(function() return Dubles.morto() end), nil, "sem controle")
end)

prova("o gancho que falha tenta de novo e o pulso dura o prazo", function()
    local relogio = Dubles.relogio(0)
    local leitura = Leitura.nova({ganchos = {{sinal = "aparou", funcao = "/Script/X.Y:Z",
                                               pulso_ms = 150}}}, relogio)
    local carregada, chamar = false, nil
    local function registrar(funcao, fazer)
        if not carregada then error("UFunction not found: " .. funcao) end
        chamar = fazer
    end
    leitura:enganchar(registrar)
    igual(leitura.recusados["/Script/X.Y:Z"], true, "recusado")
    carregada = true
    leitura:enganchar(registrar)
    igual(leitura.enganchados["/Script/X.Y:Z"], true, "enganchado")
    igual(leitura:valores().aparou, 0, "antes")
    chamar()
    relogio.agora = 149
    igual(leitura:valores().aparou, 1, "no pulso")
    relogio.agora = 150
    igual(leitura:valores().aparou, 0, "depois")
end)

prova("a descoberta anota o motor, os campos com deslocamento e cada mudança", function()
    local pawn, escudo = personagem_do_kena()
    local achar = achador(pawn)
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio(5000)
    local descoberta = Descoberta.nova(arquivo, {"bow", "aim", "shield"}, relogio, false)
    descoberta:passo(achar)
    pawn.BowCharge = 0.5
    escudo.bShieldUp = true
    relogio.agora = 5300
    descoberta:passo(achar)
    local texto = table.concat(linhas(arquivo.conteudo), "\n")
    local esperadas = {
        '"classe":"BlueprintGeneratedClass /Game/BP_Kena.BP_Kena_C","endereco":"0x1000"',
        '{"endereco":"0xABC000","t":5000,"tipo":"mundo"}',
        '{"campo":"OwningGameInstance","classe":"World","desloc":"0x180","t":5000,"tipo":"motor"}',
        '{"campo":"LocalPlayers","classe":"GameInstance","desloc":"0x38","t":5000,"tipo":"motor"}',
        '{"campo":"PlayerController","classe":"Player","desloc":"0x30","t":5000,"tipo":"motor"}',
        '{"campo":"AcknowledgedPawn","classe":"PlayerController","desloc":"0x2A0","t":5000,"tipo":"motor"}',
        '{"campo":"BowCharge","desloc":"0x5F0","dono":"pawn","t":5000,"tipo":"campo","tipo_valor":"f32","valor":0}',
        '{"campo":"bIsAiming","desloc":"0x5F4","dono":"pawn","t":5000,"tipo":"campo","tipo_valor":"bool","valor":0}',
        '{"campo":"ShieldComponent","classe":"Class /Script/Kena.Escudo","desloc":"0x4A8","dono":"comp:ShieldComponent","endereco":"0x2000","saltos":1,"t":5000,"tipo":"componente"}',
        '"campo":"bShieldUp","comp_desloc":"0x4A8","desloc":"0x1C0","dono":"comp:ShieldComponent","mascara":4',
        '{"campo":"BowCharge","dono":"pawn","t":5300,"tipo":"mudou","valor":0.5}',
        '{"campo":"bShieldUp","dono":"comp:ShieldComponent","t":5300,"tipo":"mudou","valor":1}',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    assert(not texto:find('"WalkSpeed"', 1, true), "campo sem padrão não entra")
    igual(select(2, texto:gsub('"tipo":"motor"', "")), 4, "o motor sai uma vez por personagem")
end)

local function personagem_grande(componentes, campos)
    local props, valores = {}, {}
    for c = 1, componentes do
        local lista, dados = {}, {}
        for f = 1, campos do
            lista[#lista + 1] = Dubles.propriedade("HitValor" .. f, "FloatProperty", 0x100 + 4 * f)
            dados["HitValor" .. f] = f
        end
        local nome = "Comp" .. c
        valores[nome] = Dubles.objeto(0x10000 + c, Dubles.classe("Class /Script/Jogo.C" .. c, lista),
                                      dados, {tipos = {["/Script/Engine.ActorComponent"] = true}})
        props[#props + 1] = Dubles.propriedade(nome, "ObjectProperty", 0x600 + 8 * c)
    end
    return Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", props), valores)
end

local function sem_tempo(texto)
    local saida = {}
    for _, linha in ipairs(linhas(texto)) do
        saida[#saida + 1] = (linha:gsub(',?"t":[%d.]+', ""))
    end
    return table.concat(saida, "\n")
end

prova("a descoberta se fatia com teto por volta e acaba igual à inteira", function()
    local inteira = Dubles.arquivo()
    local pawn = personagem_grande(30, 12)
    local achar = achador(pawn)
    Descoberta.nova(inteira, {"hit"}, Dubles.relogio(0), false, {teto_ms = math.huge}):passo(achar)
    local fatiada = Dubles.arquivo()
    local relogio = Dubles.relogio_que_anda(0, 0.25)
    local descoberta = Descoberta.nova(fatiada, {"hit"}, relogio, false, {teto_ms = 1})
    local voltas, pior = 0, 0
    repeat
        local antes = relogio.agora
        descoberta:passo(achar)
        voltas = voltas + 1
        pior = math.max(pior, relogio.agora - antes)
    until descoberta.rotina == nil or voltas > 10000
    assert(voltas > 20, "a volta inteira coube numa fatia só: " .. voltas)
    assert(pior <= 2.5, "uma fatia passou do teto: " .. pior .. " ms")
    igual(sem_tempo(fatiada.conteudo), sem_tempo(inteira.conteudo), "a fatiada anota o mesmo")
    igual(select(2, inteira.conteudo:gsub('"tipo":"campo"', "")), 30 * 12, "campos")
end)

prova("a descoberta para sozinha no prazo e não procura mais nada", function()
    local pawn = personagem_grande(2, 2)
    local achar, chamadas = achador(pawn), 0
    local function contando(nome) chamadas = chamadas + 1 return achar(nome) end
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio(0)
    local descoberta = Descoberta.nova(arquivo, {"hit"}, relogio, false, {prazo_ms = 60000})
    igual(descoberta:passo(contando), true, "no começo")
    relogio.agora = 60000
    igual(descoberta:passo(contando), false, "no prazo")
    local depois = chamadas
    relogio.agora = 90000
    igual(descoberta:passo(contando), false, "depois do prazo")
    igual(chamadas, depois, "achar depois do fim")
    assert(arquivo.fechado, "o arquivo ficou aberto")
    assert(arquivo.conteudo:find('{"motivo":"prazo","t":60000,"tipo":"fim"}', 1, true), arquivo.conteudo)
end)

local function heroi_que_apanha()
    local recurso = Dubles.classe("ScriptStruct /Script/Jogo.Recurso", {
        Dubles.propriedade("Atual", "FloatProperty", 0x0),
        Dubles.propriedade("Maximo", "FloatProperty", 0x4),
    })
    local vetor = Dubles.classe("ScriptStruct /Script/CoreUObject.Vector", {
        Dubles.propriedade("X", "FloatProperty", 0x0),
    })
    local recursos = Dubles.objeto(0x3000, Dubles.classe("Class /Script/Jogo.ResourcesComponent", {
        Dubles.propriedade("Vida", "StructProperty", 0x100, nil, {estrutura = recurso}),
        Dubles.propriedade("Folego", "StructProperty", 0x108, nil, {estrutura = recurso}),
        Dubles.propriedade("Cargas", "ArrayProperty", 0x110, nil, {
            interno = Dubles.propriedade("Cargas", "StructProperty", 0, nil, {estrutura = recurso})}),
        Dubles.propriedade("Onde", "StructProperty", 0x120, nil, {estrutura = vetor}),
    }), {Vida = Dubles.estrutura({Atual = 100.0, Maximo = 100.0}),
         Folego = Dubles.estrutura({Atual = 50.0, Maximo = 50.0}),
         Cargas = Dubles.arranjo({Dubles.estrutura({Atual = 3, Maximo = 3})}),
         Onde = Dubles.estrutura({X = 9.0})},
       {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local resposta = Dubles.objeto(0x4000, Dubles.classe("Class /Script/Jogo.HitResponseComponent", {
        Dubles.propriedade("Contador", "IntProperty", 0x40),
    }), {Contador = 0}, {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local pawn = Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", {
        Dubles.propriedade("LastHit", "BoolProperty", 0x700, 1),
        Dubles.propriedade("Resources", "ObjectProperty", 0x660),
        Dubles.propriedade("PlayerHitResponse", "ObjectProperty", 0x668),
    }), {LastHit = false, Resources = recursos, PlayerHitResponse = resposta})
    return pawn, recursos, resposta
end

prova("a descoberta abre a estrutura e o arranjo do componente e acha a vida que cai no dano", function()
    local pawn, recursos, resposta = heroi_que_apanha()
    local achar = achador(pawn)
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio(1000)
    local descoberta = Descoberta.nova(arquivo, {"hit"}, relogio, false,
                                       {estruturas_de_fora = {"Vector"}, parar_com_a_vida = 3})
    local function volta(agora)
        relogio.agora = agora
        return descoberta:passo(achar)
    end
    volta(1000)
    recursos.Folego.Atual = 40.0
    volta(1300)
    volta(4000)
    pawn.LastHit = true
    recursos.Vida.Atual = 75.0
    recursos.Cargas[1].Atual = 2
    volta(4300)
    recursos.Vida.Atual = 50.0
    resposta.Contador = 1
    volta(7000)
    pawn.LastHit = false
    recursos.Vida.Atual = 25.0
    recursos.Folego.Atual = 30.0
    igual(volta(10000), true, "a terceira queda espera a janela")
    igual(volta(12500), false, "a descoberta para depois de achar a vida três vezes")
    local texto = arquivo.conteudo
    local esperadas = {
        '"aberto":true,"campo":"Vida","classe":"ScriptStruct /Script/Jogo.Recurso","comp_desloc":"0x660","conteiner":"estrutura","desloc":"0x100","dono":"comp:Resources"',
        '"aberto":true,"campo":"Cargas","classe":"ArrayProperty","comp_desloc":"0x660","conteiner":"arranjo","desloc":"0x110","dono":"comp:Resources","itens":1',
        '{"campo":"Vida.Atual","comp_desloc":"0x660","desloc":"0x100","dono":"comp:Resources","t":4300,"tipo":"campo","tipo_valor":"f32","valor":75}',
        '{"caminho":"comp:Resources.Vida.Atual","caminho_do_mapa":"{\'Resources\', \'Vida\', \'Atual\'}","campo":"Vida.Atual","comp_desloc":"0x660","de":100,"desloc":"0x100","dono":"comp:Resources","para":75,"sem_dano":0,"sinal":"pawn:LastHit","t":4300,"tipo":"vida","tipo_valor":"f32","vezes":1}',
        '"campo":"Cargas[1].Atual","comp_desloc":"0x660","dono":"comp:Resources","por_ponteiro":true,"t":4300,"tipo":"campo"',
        '"caminho":"comp:Resources.Vida.Atual","caminho_do_mapa":"{\'Resources\', \'Vida\', \'Atual\'}","campo":"Vida.Atual","comp_desloc":"0x660","de":75,"desloc":"0x100","dono":"comp:Resources","para":50,"sem_dano":0,"sinal":"comp:PlayerHitResponse:Contador","t":7000,"tipo":"vida","tipo_valor":"f32","vezes":2}',
        '"caminho":"comp:Resources.Folego.Atual","caminho_do_mapa":"{\'Resources\', \'Folego\', \'Atual\'}","campo":"Folego.Atual","comp_desloc":"0x660","de":40,"desloc":"0x108","dono":"comp:Resources","para":30,"sem_dano":1',
        '{"caminho":"comp:Resources.Vida.Atual","motivo":"vida","t":12500,"tipo":"fim","vezes":3}',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    assert(not texto:find("Onde", 1, true), "a estrutura de fora entrou")
    assert(not texto:find('"de":50,"desloc":"0x108"', 1, true), "a queda sem dano virou vida")
    igual(select(2, texto:gsub('"tipo":"vida"', "")), 5, "linhas de vida")
end)

prova("a leitura do arranjo que encolheu não passa do fim nem faz o UE4SS crescer o arranjo", function()
    local pawn, recursos = heroi_que_apanha()
    local achar = achador(pawn)
    local relogio = Dubles.relogio(1000)
    local descoberta = Descoberta.nova(Dubles.arquivo(), {"hit"}, relogio, false, {})
    descoberta:passo(achar)
    table.remove(recursos.Cargas.itens)
    relogio.agora = 1300
    descoberta:passo(achar)
    igual(Leitura.valor(recursos, {"Cargas", 1, "Atual"}), nil, "item que saiu")
    igual(Descoberta.ler(recursos, {"Cargas", 2, "Atual"}), nil, "item que nunca houve")
    igual(recursos.Cargas.crescimentos, 0, "itens zerados postos no arranjo do jogo")
    igual(recursos.Cargas:GetArrayNum(), 0, "tamanho do arranjo do jogo")
end)

local function heroi_simples(campos, componentes)
    local props, valores = {}, {}
    for i, campo in ipairs(campos) do
        props[#props + 1] = Dubles.propriedade(campo[1], campo[2], 0x700 + 8 * i)
        valores[campo[1]] = campo[3]
    end
    for i, comp in ipairs(componentes or {}) do
        props[#props + 1] = Dubles.propriedade(comp[1], "ObjectProperty", 0x600 + 8 * i)
        valores[comp[1]] = comp[2]
    end
    return Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", props), valores)
end

local function descobrindo(pawn, opcoes)
    local achar = achador(pawn)
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio(1000)
    local descoberta = Descoberta.nova(arquivo, {"hit"}, relogio, false, opcoes or {})
    return function(agora)
        relogio.agora = agora
        return descoberta:passo(achar)
    end, arquivo
end

prova("quem dá o golpe não é sinal de dano", function()
    local golpes = Dubles.objeto(0x5000, Dubles.classe("Class /Script/Jogo.DamageDealer", {
        Dubles.propriedade("Golpes", "IntProperty", 0x40),
    }), {Golpes = 0}, {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local pawn = heroi_simples({{"Vida", "FloatProperty", 100.0}}, {{"DamageDealer", golpes}})
    local volta, arquivo = descobrindo(pawn)
    volta(1000)
    golpes.Golpes = 1
    pawn.Vida = 90.0
    volta(1300)
    assert(not arquivo.conteudo:find('"tipo":"vida"', 1, true), arquivo.conteudo)
end)

prova("o campo que também cai sem dano não encerra a descoberta", function()
    local pawn = heroi_simples({{"LastHit", "BoolProperty", false}, {"Folego", "FloatProperty", 100.0}})
    local volta, arquivo = descobrindo(pawn)
    volta(1000)
    pawn.Folego = 90.0
    volta(1300)
    volta(4000)
    for i, agora in ipairs({4300, 7000, 10000}) do
        pawn.LastHit = i % 2 == 1
        pawn.Folego = pawn.Folego - 10
        igual(volta(agora), true, "segue em " .. agora)
    end
    igual(select(2, arquivo.conteudo:gsub('"tipo":"vida"', "")), 3, "linhas de vida")
    assert(arquivo.conteudo:find('"sem_dano":1,"sinal":"pawn:LastHit","t":10000,"tipo":"vida"', 1, true),
           arquivo.conteudo)
end)

prova("o dano que segue mexendo dentro da janela é um evento só", function()
    local pawn = heroi_simples({{"LastHit", "BoolProperty", false}, {"Vida", "FloatProperty", 100.0}})
    local volta, arquivo = descobrindo(pawn)
    volta(1000)
    for i, agora in ipairs({1300, 1600, 1900, 2200}) do
        pawn.LastHit = i % 2 == 1
        pawn.Vida = pawn.Vida - 5
        igual(volta(agora), true, "segue em " .. agora)
    end
    igual(select(2, arquivo.conteudo:gsub('"tipo":"vida"', "")), 1, "linhas de vida")
end)

prova("a rodada nova espera o intervalo depois da anterior", function()
    local pawn = heroi_simples({{"HitConta", "IntProperty", 0}})
    local volta, arquivo = descobrindo(pawn, {intervalo_ms = 250})
    volta(1000)
    pawn.HitConta = 1
    volta(1100)
    assert(not arquivo.conteudo:find('"tipo":"mudou"', 1, true), "leu antes do intervalo")
    volta(1250)
    assert(arquivo.conteudo:find('{"campo":"HitConta","dono":"pawn","t":1250,"tipo":"mudou","valor":1}',
                                 1, true), arquivo.conteudo)
end)

prova("a ponte com campos na receita procura o controle uma vez em 100 voltas", function()
    package.loaded["jogos.4344"] = {campos = {{sinal = "arco", caminho = {"BowCharge"}}}, ganchos = {}}
    package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = false,
                                procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                padroes = {}, descoberta_opcoes = {}}
    package.loaded["main"] = nil
    local Ponte = require("main")
    local achar = achador(personagem_do_kena())
    local chamadas = 0
    local passo = Ponte.montar({getenv = function(nome) return ({SteamAppId = "4344"})[nome] end,
                                relogio = Dubles.relogio(0), abrir = Dubles.abridor(),
                                achar = function(nome) chamadas = chamadas + 1 return achar(nome) end,
                                registrar = function() end})
    for _ = 1, 100 do passo() end
    igual(chamadas, 1, "FindFirstOf com campos")
end)

prova("o laço normal procura o controle uma vez e só o procura de novo quando ele morre", function()
    local pawn = personagem_do_kena()
    local achar, controle = achador(pawn)
    local chamadas = 0
    local function contando(nome) chamadas = chamadas + 1 return achar(nome) end
    local relogio = Dubles.relogio(0)
    local lembrado = Leitura.lembrar(contando, relogio, 1000, 5000)
    for t = 0, 3300, 33 do
        relogio.agora = t
        igual(Leitura.personagem(lembrado), pawn, "personagem em " .. t)
    end
    igual(chamadas, 1, "FindFirstOf com o controle vivo")
    relogio.agora = 5000
    lembrado("PlayerController")
    igual(chamadas, 2, "renovado a cada 5 s")
    local morto = false
    controle.IsValid = function() return not morto end
    morto = true
    for t = 5033, 6100, 33 do
        relogio.agora = t
        igual(Leitura.personagem(lembrado), nil, "sem controle em " .. t)
    end
    igual(chamadas, 3, "procura de novo uma vez por segundo, no máximo")
end)

prova("a ponte sem campos na receita não procura o personagem", function()
    package.loaded["jogos.4343"] = {campos = {}, ganchos = {}}
    package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = false,
                                procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                padroes = {}, descoberta_opcoes = {}}
    package.loaded["main"] = nil
    local Ponte = require("main")
    local chamadas = 0
    local abrir = Dubles.abridor()
    local passo = Ponte.montar({getenv = function(nome) return ({SteamAppId = "4343"})[nome] end,
                                relogio = Dubles.relogio(0), abrir = abrir,
                                achar = function() chamadas = chamadas + 1 return Dubles.morto() end,
                                registrar = function() end})
    for _ = 1, 100 do passo() end
    igual(chamadas, 0, "FindFirstOf sem campos")
end)

prova("o JSON escapa aspas e controle e larga o NaN", function()
    igual(Descoberta.json({b = 'a"b\n', a = 0 / 0, c = true}), '{"a":null,"b":"a\\"b\\n","c":true}',
          "json")
end)

prova("a ponte monta pelo appid, lê o mapa e escreve a caixa no TEMP do prefixo", function()
    local pawn = personagem_do_kena()
    local achar = achador(pawn)
    package.loaded["jogos.4242"] = {
        campos = {{sinal = "arco_carga", caminho = {"BowCharge"}},
                  {sinal = "escudo", caminho = {"ShieldComponent", "bShieldUp"}}},
        ganchos = {},
    }
    package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = false,
                                procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                padroes = {}, descoberta_opcoes = {}}
    package.loaded["main"] = nil
    local Ponte = require("main")
    local abrir, abertos = Dubles.abridor()
    local relogio = Dubles.relogio(0)
    local ambiente = {SteamAppId = "4242", TEMP = "C:\\users\\steamuser\\AppData\\Local\\Temp"}
    local passo = Ponte.montar({getenv = function(nome) return ambiente[nome] end,
                                relogio = relogio, abrir = abrir, achar = achar,
                                registrar = function() end})
    pawn.BowCharge = 0.25
    passo()
    local caixa = abertos["C:\\users\\steamuser\\AppData\\Local\\Temp\\hefesto-ponte-4242.txt"]
    assert(caixa, "a caixa não abriu no TEMP")
    igual(caixa.conteudo:match("^[^\n]*"), "HP1|1|0|arco_carga=0.25;escudo=0;ponte_viva=1|1",
          "registro")
end)

local function heroi_com_erro_no_meio()
    local torta = Dubles.classe("ScriptStruct /Script/Jogo.Torta", {
        Dubles.propriedade("Torto", "FloatProperty", {}),
    })
    local quebrado = Dubles.objeto(0x6000, Dubles.classe("Class /Script/Jogo.Quebrado", {
        Dubles.propriedade("Quebra", "StructProperty", 0x40, nil, {estrutura = torta}),
    }), {Quebra = Dubles.estrutura({Torto = 2})},
                                   {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local escudo = Dubles.objeto(0x2000, Dubles.classe("Class /Script/Jogo.Escudo", {
        Dubles.propriedade("HitConta", "IntProperty", 0x40),
    }), {HitConta = 0}, {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local pawn = Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", {
        Dubles.propriedade("HitAntes", "FloatProperty", 0x700),
        Dubles.propriedade("Quebra", "StructProperty", 0x708, nil, {estrutura = torta}),
        Dubles.propriedade("HitDepois", "FloatProperty", 0x710),
        Dubles.propriedade("Quebrado", "ObjectProperty", 0x718),
        Dubles.propriedade("ShieldComponent", "ObjectProperty", 0x720),
    }), {HitAntes = 1, Quebra = Dubles.estrutura({Torto = 2}), HitDepois = 3, Quebrado = quebrado,
         ShieldComponent = escudo})
    return pawn, escudo
end

prova("o erro no meio da volta vira uma linha erro e a volta segue até os componentes", function()
    local pawn, escudo = heroi_com_erro_no_meio()
    local achar = achador(pawn)
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio_que_anda(0, 0.25)
    local descoberta = Descoberta.nova(arquivo, {"hit"}, relogio, false, {teto_ms = 1})
    local voltas, cedeu = 0, false
    repeat
        local ok, erro = pcall(descoberta.passo, descoberta, achar)
        assert(ok, "o passo levantou: " .. tostring(erro))
        voltas = voltas + 1
        cedeu = cedeu or descoberta.rotina ~= nil
    until (descoberta.rotina == nil and voltas > 1) or voltas > 10000
    assert(cedeu, "a volta nunca cedeu a fatia")
    escudo.HitConta = 1
    for _ = 1, 4000 do descoberta:passo(achar) end
    local texto = arquivo.conteudo
    local esperadas = {
        '"onde":"pawn.Quebra","t":',
        '"onde":"comp:Quebrado.Quebra","t":',
        '"campo":"HitDepois","desloc":"0x710","dono":"pawn"',
        '{"campo":"ShieldComponent","classe":"Class /Script/Jogo.Escudo","desloc":"0x720",',
        '"campo":"HitConta","comp_desloc":"0x720","desloc":"0x40","dono":"comp:ShieldComponent"',
        '{"campo":"HitConta","dono":"comp:ShieldComponent",',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    igual(select(2, texto:gsub('"tipo":"erro"', "")), 2, "linhas de erro")
    igual(select(2, texto:gsub('"tipo":"personagem"', "")), 1, "a volta recomeçou à toa")
    igual(descoberta.personagem, 0x1000, "o personagem marcado ao fim da volta")
end)

prova("o erro que derruba o passo sai no log do UE4SS uma vez e na descoberta", function()
    local pawn = heroi_simples({{"HitConta", "IntProperty", 0}})
    pawn.GetAddress = function() error("endereço ilegível", 0) end
    local achar = achador(pawn)
    package.loaded["jogos.4345"] = {campos = {}, ganchos = {}}
    package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = true,
                                procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                padroes = {}, descoberta_opcoes = {intervalo_ms = 0}}
    package.loaded["main"] = nil
    local Ponte = require("main")
    local abrir, abertos = Dubles.abridor()
    local ditos = {}
    local relogio = Dubles.relogio(0)
    local passo = Ponte.montar({getenv = function(nome)
                                    return ({SteamAppId = "4345", TEMP = "T"})[nome]
                                end,
                                relogio = relogio, abrir = abrir, achar = achar,
                                registrar = function() end, separador = "/",
                                dizer = function(texto) ditos[#ditos + 1] = texto end})
    for t = 1, 5 do
        relogio.agora = t * 300
        passo()
    end
    igual(#ditos, 1, "linhas no log do UE4SS")
    assert(ditos[1]:find("[HefestoPonte] descoberta: endereço ilegível", 1, true), ditos[1])
    local jsonl = abertos["T/hefesto-ponte-descoberta-4345.jsonl"].conteudo
    assert(jsonl:find('"erro":"endereço ilegível","onde":"volta"', 1, true), jsonl)
end)

local GUID = "0123456789ABCDEF0123456789ABCDEF"

local function heroi_com_trilha_de_dano()
    local componente = {["/Script/Engine.ActorComponent"] = true}
    local pisca = Dubles.objeto(0x7000, Dubles.classe("Class /Script/Engine.TimelineComponent", {}),
                                {}, {tipos = {["/Script/Engine.ActorComponent"] = true,
                                              ["/Script/Engine.TimelineComponent"] = true}})
    local curva = Dubles.classe("ScriptStruct /Script/Engine.RichCurve", {
        Dubles.propriedade("DefaultValue", "FloatProperty", 0x0),
    })
    local corpo = Dubles.objeto(0x8000, Dubles.classe("Class /Script/Jogo.Corpo", {
        Dubles.propriedade("Pose", "FloatProperty", 0x40),
    }), {Pose = 1.0}, {tipos = componente})
    local recursos = Dubles.objeto(0x3000, Dubles.classe("Class /Script/Jogo.Recursos", {
        Dubles.propriedade("Vida", "FloatProperty", 0x40),
    }), {Vida = 100.0}, {tipos = componente})
    local pawn = Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", {
        Dubles.propriedade("Pisca_DamageTrilha_" .. GUID, "FloatProperty", 0x700),
        Dubles.propriedade("Pisca_Fade_" .. GUID, "FloatProperty", 0x704),
        Dubles.propriedade("DamageFade", "FloatProperty", 0x708),
        Dubles.propriedade("Brilho", "FloatProperty", 0x70C),
        Dubles.propriedade("Curva", "StructProperty", 0x710, nil, {estrutura = curva}),
        Dubles.propriedade("Pisca", "ObjectProperty", 0x780),
        Dubles.propriedade("Corpo", "ObjectProperty", 0x788),
        Dubles.propriedade("Resources", "ObjectProperty", 0x790),
    }), {["Pisca_DamageTrilha_" .. GUID] = 0.0, ["Pisca_Fade_" .. GUID] = 1.0, DamageFade = 1.0,
         Brilho = 0.0, Curva = Dubles.estrutura({DefaultValue = 1.0}), Pisca = pisca, Corpo = corpo,
         Resources = recursos})
    return pawn, corpo, recursos
end

prova("a trilha do dano, a curva e o que volta na janela nunca são a vida", function()
    local pawn, corpo, recursos = heroi_com_trilha_de_dano()
    local config = dofile(aqui .. "../HefestoPonte/Scripts/config.lua")
    local volta, arquivo = descobrindo(pawn, config.descoberta_opcoes)
    volta(1000)
    for golpe = 1, 4 do
        local agora = 1000 + 3000 * golpe
        pawn["Pisca_DamageTrilha_" .. GUID] = 0.41
        pawn.Brilho = 0.5
        if golpe <= 3 then
            pawn["Pisca_Fade_" .. GUID] = pawn["Pisca_Fade_" .. GUID] - 0.25
            pawn.DamageFade = pawn.DamageFade - 0.25
            pawn.Curva.DefaultValue = pawn.Curva.DefaultValue - 0.25
            corpo.Pose = 0.8
        end
        if golpe >= 2 then
            recursos.Vida = recursos.Vida - 20
        end
        igual(volta(agora), true, "o golpe " .. golpe .. " encerrou")
        pawn["Pisca_DamageTrilha_" .. GUID] = 0.0
        pawn.Brilho = 0.0
        corpo.Pose = 1.0
        igual(volta(agora + 300), true, "a trilha descendo no golpe " .. golpe .. " encerrou")
    end
    igual(volta(15500), false, "a vida firme encerra")
    local texto = arquivo.conteudo
    assert(texto:find('{"caminho":"comp:Resources.Vida","motivo":"vida","t":15500,"tipo":"fim","vezes":3}',
                      1, true), texto)
    assert(not texto:find('"caminho":"pawn.Pisca_', 1, true), "a trilha virou vida\n" .. texto)
    assert(not texto:find('"caminho":"pawn.DamageFade"', 1, true), "o sinal virou vida\n" .. texto)
    assert(not texto:find('"caminho":"pawn.Brilho"', 1, true), "o que subiu e caiu virou vida\n" .. texto)
    assert(not texto:find("DefaultValue", 1, true), "a curva entrou\n" .. texto)
    igual(select(2, texto:gsub('"tipo":"voltou"', "")), 3, "a pose que volta na janela")
end)

prova("a vida com hit no nome segue vida, e o sinal vem de outro campo", function()
    local pawn = heroi_simples({{"LastHit", "BoolProperty", false}, {"HitPoints", "IntProperty", 100}})
    local config = dofile(aqui .. "../HefestoPonte/Scripts/config.lua")
    local volta, arquivo = descobrindo(pawn, config.descoberta_opcoes)
    volta(1000)
    for golpe = 1, 3 do
        pawn.LastHit = golpe % 2 == 1
        pawn.HitPoints = pawn.HitPoints - 10
        volta(1000 + 3000 * golpe)
    end
    igual(volta(12500), false, "a vida firme encerra")
    assert(arquivo.conteudo:find('"caminho":"pawn.HitPoints","motivo":"vida"', 1, true), arquivo.conteudo)
end)

local function heroi_com_a_vida_longe()
    local mundo = Dubles.objeto(0xABC000, Dubles.classe("Class /Script/Engine.World", {}))
    local ator = {["/Script/Engine.Actor"] = true}
    local atributo = Dubles.classe("ScriptStruct /Script/Jogo.Atributo", {
        Dubles.propriedade("BaseValue", "FloatProperty", 0x0),
        Dubles.propriedade("CurrentValue", "FloatProperty", 0x4),
    })
    local longe = Dubles.objeto(0xB000, Dubles.classe("Class /Script/Jogo.Longe", {
        Dubles.propriedade("Vida", "FloatProperty", 0x30),
    }), {Vida = 100.0}, {tipos = ator, mundo = mundo})
    local conjunto = Dubles.objeto(0xA000, Dubles.classe("Class /Script/Jogo.Atributos", {
        Dubles.propriedade("Health", "StructProperty", 0x30, nil, {estrutura = atributo}),
        Dubles.propriedade("Mais", "ObjectProperty", 0x40),
    }), {Health = Dubles.estrutura({BaseValue = 100.0, CurrentValue = 100.0}), Mais = longe},
       {mundo = mundo})
    local estado = Dubles.objeto(0x9000, Dubles.classe("Class /Script/Jogo.Estado", {
        Dubles.propriedade("Atributos", "ArrayProperty", 0x300, nil, {
            interno = Dubles.propriedade("Atributos", "ObjectProperty", 0)}),
        Dubles.propriedade("PawnPrivate", "ObjectProperty", 0x308),
    }), {Atributos = Dubles.arranjo({conjunto})}, {tipos = ator, mundo = mundo})
    local malha = Dubles.objeto(0xF000, Dubles.classe("Class /Script/Engine.SkeletalMesh", {
        Dubles.propriedade("Escala", "FloatProperty", 0x30),
    }), {Escala = 1.0})
    local mira = Dubles.objeto(0x2000, Dubles.classe("Class /Script/Jogo.Mira", {
        Dubles.propriedade("Dono", "ObjectProperty", 0x40),
    }), {}, {tipos = {["/Script/Engine.ActorComponent"] = true}, mundo = mundo})
    local controle = Dubles.objeto(0xD000, Dubles.classe("Class /Script/Engine.PlayerController", {
        Dubles.propriedade("AcknowledgedPawn", "ObjectProperty", 0x2A0),
        Dubles.propriedade("PlayerState", "ObjectProperty", 0x2A8),
    }), {PlayerState = estado}, {tipos = ator, mundo = mundo})
    local pawn = Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", {
        Dubles.propriedade("LastHit", "BoolProperty", 0x700, 1),
        Dubles.propriedade("Controller", "ObjectProperty", 0x258),
        Dubles.propriedade("PlayerState", "ObjectProperty", 0x260),
        Dubles.propriedade("Mira", "ObjectProperty", 0x268),
        Dubles.propriedade("Malha", "ObjectProperty", 0x270),
    }), {LastHit = false, Controller = controle, PlayerState = estado, Mira = mira, Malha = malha},
       {tipos = ator, mundo = mundo})
    controle.AcknowledgedPawn, estado.PawnPrivate, mira.Dono = pawn, pawn, pawn
    return pawn, conjunto, longe, malha
end

prova("a descoberta segue os objetos até dois saltos, uma vez por endereço, e dá o caminho do mapa", function()
    local pawn, conjunto, longe, malha = heroi_com_a_vida_longe()
    local volta, arquivo = descobrindo(pawn)
    volta(1000)
    for golpe = 1, 3 do
        pawn.LastHit = golpe % 2 == 1
        conjunto.Health.CurrentValue = conjunto.Health.CurrentValue - 10
        longe.Vida = longe.Vida - 10
        malha.Escala = malha.Escala - 0.1
        igual(volta(1000 + 3000 * golpe), true, "o golpe " .. golpe .. " encerrou")
    end
    igual(volta(12500), false, "a vida a dois saltos encerra")
    local texto = arquivo.conteudo
    local esperadas = {
        '"campo":"PlayerState","classe":"Class /Script/Jogo.Estado","desloc":"0x260","dono":"pawn.PlayerState","endereco":"0x9000","saltos":1,',
        '"campo":"Atributos[1]","classe":"Class /Script/Jogo.Atributos","dono":"pawn.PlayerState.Atributos[1]","endereco":"0xA000","saltos":2,',
        '"caminho":"pawn.PlayerState.Atributos[1].Health.CurrentValue","caminho_do_mapa":"{\'PlayerState\', \'Atributos\', 1, \'Health\', \'CurrentValue\'}"',
        '{"caminho":"pawn.PlayerState.Atributos[1].Health.CurrentValue","motivo":"vida","t":12500,"tipo":"fim","vezes":3}',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    assert(texto:find('"campo":"Health.CurrentValue","de":100,"dono":"pawn.PlayerState.Atributos[1]","para":90,',
                      1, true), "o objeto longe levou deslocamento\n" .. texto)
    for _, endereco in ipairs({"0x1000", "0x2000", "0x9000", "0xA000", "0xD000"}) do
        igual(select(2, texto:gsub('"endereco":"' .. endereco .. '"', "")), 1, "o endereço " .. endereco)
    end
    assert(not texto:find("0xB000", 1, true), "passou de dois saltos\n" .. texto)
    assert(not texto:find("0xF000", 1, true), "abriu o que não é do mundo\n" .. texto)
    igual(Leitura.valor(pawn, {"PlayerState", "Atributos", 1, "Health", "CurrentValue"}), 70.0,
          "o caminho do mapa lê a vida")
end)

local function recursos_com_funcao(valores)
    local recursos = Dubles.objeto(0x3000, Dubles.classe("Class /Script/Jogo.Recursos", {}), {})
    function recursos:Porcento(indice, fora)
        if indice == 5 then error("tipo fora do enum", 0) end
        if fora then
            fora.Saida = valores[indice]
            return true
        end
        return valores[indice]
    end
    return recursos
end

prova("a sonda chama a função para cada índice e anota só o que muda", function()
    local Sonda = require("sonda")
    local valores = {[0] = 0, 1.0, 1.0, 0.5, 0.0}
    local recursos = recursos_com_funcao(valores)
    local procurados = {}
    local function achar(nome)
        procurados[#procurados + 1] = nome
        return nome == "Recursos" and recursos or Dubles.morto()
    end
    local arquivo = Dubles.arquivo()
    local relogio = Dubles.relogio(0)
    local sonda = Sonda.nova(arquivo, {classe = "Recursos", funcao = "Porcento", saida = "Saida"},
                             achar, relogio)
    igual(sonda:passo(), true, "primeira")
    local primeiras = select(2, arquivo.conteudo:gsub('"tipo":"sonda"', ""))
    igual(primeiras, 12, "seis índices nas duas formas")
    relogio.agora = 500
    sonda:passo()
    igual(select(2, arquivo.conteudo:gsub('"tipo":"sonda"', "")), 12, "nada mudou, nada anotado")
    valores[1] = 0.75
    relogio.agora = 700
    sonda:passo()
    igual(select(2, arquivo.conteudo:gsub('"tipo":"sonda"', "")), 12, "antes do intervalo")
    relogio.agora = 1000
    sonda:passo()
    local texto = arquivo.conteudo
    igual(select(2, texto:gsub('"tipo":"sonda"', "")), 14, "o índice que caiu, nas duas formas")
    local esperadas = {
        '{"classe":"Recursos","endereco":"0x3000","funcao":"Porcento","t":0,"tipo":"sonda_achou"}',
        '{"forma":"direta","indice":1,"retorno":0.75,"t":1000,"tipo":"sonda","tipo_retorno":"number"}',
        '{"fora_Saida":0.75,"forma":"tabela","indice":1,"retorno":true,"saida":0.75,"t":1000,"tipo":"sonda","tipo_retorno":"boolean"}',
        '{"erro":"tipo fora do enum","forma":"direta","indice":5,"t":0,"tipo":"sonda"}',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    relogio.agora = 10 * 60 * 1000
    igual(sonda:passo(), false, "o prazo encerra")
    assert(arquivo.fechado, "o arquivo ficou aberto")
    local classes = {}
    for _, nome in ipairs(procurados) do
        if nome ~= "PlayerController" then classes[#classes + 1] = nome end
    end
    igual(table.concat(classes, ","), "Recursos", "FindFirstOf da classe pedida")
end)

prova("a ponte com a sonda pedida escreve no TEMP do prefixo, e sem ela não abre nada", function()
    local valores = {[0] = 0, 1.0, 1.0, 0.5, 0.0}
    local recursos = recursos_com_funcao(valores)
    for _, pedido in ipairs({{classe = "Recursos", funcao = "Porcento", saida = "Saida"}, false}) do
        package.loaded["jogos.4346"] = {campos = {}, ganchos = {}}
        package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = false,
                                    procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                    padroes = {}, descoberta_opcoes = {}, sonda = pedido or nil}
        package.loaded["main"] = nil
        local Ponte = require("main")
        local abrir, abertos = Dubles.abridor()
        local passo = Ponte.montar({getenv = function(nome)
                                        return ({SteamAppId = "4346", TEMP = "T"})[nome]
                                    end,
                                    relogio = Dubles.relogio(0), abrir = abrir,
                                    achar = function() return recursos end,
                                    registrar = function() end, separador = "/"})
        passo()
        local sonda = abertos["T/hefesto-ponte-sonda-4346.jsonl"]
        if pedido then
            assert(sonda and sonda.conteudo:find('"tipo":"sonda_achou"', 1, true), "a sonda não anotou")
        else
            igual(sonda, nil, "a sonda abriu sem ser pedida")
        end
    end
end)

prova("a volta que morre antes do fim recomeça inteira na seguinte", function()
    local pawn = heroi_simples({{"HitConta", "IntProperty", 0}})
    local achar = achador(pawn)
    local arquivo = Dubles.arquivo()
    local escrever, quebrou = arquivo.write, false
    function arquivo:write(texto, ...)
        if not quebrou and texto:find('"tipo":"personagem"', 1, true) then
            quebrou = true
            error("disco cheio", 0)
        end
        return escrever(self, texto, ...)
    end
    local relogio = Dubles.relogio(1000)
    local descoberta = Descoberta.nova(arquivo, {"hit"}, relogio, false, {intervalo_ms = 0})
    igual(pcall(descoberta.passo, descoberta, achar), false, "a volta morreu")
    relogio.agora = 1300
    descoberta:passo(achar)
    local texto = arquivo.conteudo
    assert(texto:find('"erro":"disco cheio","onde":"personagem"', 1, true), texto)
    assert(texto:find('"campo":"HitConta","desloc":"0x708","dono":"pawn"', 1, true), texto)
    igual(descoberta.personagem, 0x1000, "o personagem marcado na volta inteira")
end)

prova("o motor que não se deixa ler vira linha erro e a volta segue", function()
    local pawn = heroi_simples({{"HitConta", "IntProperty", 0}})
    local mundo = setmetatable(Dubles.objeto(0xABC000, Dubles.classe("Class /Script/Engine.World", {})),
                               {__index = function(_, campo)
                                   if campo == "OwningGameInstance" then error("leitura negada", 0) end
                               end})
    pawn.GetWorld = function() return mundo end
    local volta, arquivo = descobrindo(pawn)
    for t = 1, 3 do pcall(volta, 1000 * t) end
    local texto = arquivo.conteudo
    assert(texto:find('"erro":"leitura negada","onde":"motor"', 1, true), texto)
    assert(texto:find('"campo":"HitConta","desloc":"0x708","dono":"pawn"', 1, true), texto)
    igual(select(2, texto:gsub('"tipo":"personagem"', "")), 1, "a volta recomeçou à toa")
end)

prova("o objeto que dá erro ao ser seguido pula só ele", function()
    local componente = {["/Script/Engine.ActorComponent"] = true}
    local torto = Dubles.objeto(0x2100, Dubles.classe("Class /Script/Jogo.Torto", {}), {},
                                {tipos = componente})
    torto.GetAddress = function() return "sem número" end
    local escudo = Dubles.objeto(0x2000, Dubles.classe("Class /Script/Jogo.Escudo", {
        Dubles.propriedade("HitConta", "IntProperty", 0x40),
    }), {HitConta = 0}, {tipos = componente})
    local pawn = heroi_simples({}, {{"Torto", torto}, {"ShieldComponent", escudo}})
    local volta, arquivo = descobrindo(pawn)
    for t = 1, 3 do pcall(volta, 1000 * t) end
    local texto = arquivo.conteudo
    assert(texto:find('"onde":"pawn.Torto"', 1, true), texto)
    assert(texto:find('"campo":"HitConta","comp_desloc":"0x610","desloc":"0x40","dono":"comp:ShieldComponent"',
                      1, true), texto)
    igual(select(2, texto:gsub('"tipo":"personagem"', "")), 1, "a volta recomeçou à toa")
end)

prova("o componente num arranjo do personagem não ganha deslocamento que não tem", function()
    local peca = Dubles.objeto(0x2200, Dubles.classe("Class /Script/Jogo.Peca", {
        Dubles.propriedade("HitConta", "IntProperty", 0x40),
    }), {HitConta = 0}, {tipos = {["/Script/Engine.ActorComponent"] = true}})
    local pawn = Dubles.objeto(0x1000, Dubles.classe("Class /Script/Jogo.Heroi", {
        Dubles.propriedade("Partes", "ArrayProperty", 0x700, nil, {
            interno = Dubles.propriedade("Partes", "ObjectProperty", 0)}),
    }), {Partes = Dubles.arranjo({peca})})
    local volta, arquivo = descobrindo(pawn)
    volta(1000)
    local texto = arquivo.conteudo
    assert(texto:find('"dono":"pawn.Partes[1]","endereco":"0x2200","saltos":1,', 1, true), texto)
    assert(texto:find('{"campo":"HitConta","dono":"pawn.Partes[1]","por_ponteiro":true,', 1, true), texto)
    igual(Leitura.valor(pawn, {"Partes", 1, "HitConta"}), 0, "o caminho do mapa lê o campo")
end)

prova("a sonda prefere o objeto do personagem ao primeiro que o jogo achar", function()
    local Sonda = require("sonda")
    local pawn = heroi_simples({})
    local base = achador(pawn)
    local outro = Dubles.objeto(0x5000, Dubles.classe("Class /Script/Jogo.Inimigo", {}))
    local dele = recursos_com_funcao({[0] = 0, 0.3, 0.3, 0.3, 0.3})
    dele.GetOuter = function() return outro end
    local meu = recursos_com_funcao({[0] = 0, 1.0, 0.5, 0.5, 0.5})
    meu.GetAddress = function() return 0x3100 end
    meu.GetOuter = function() return pawn end
    local function achar(nome)
        if nome == "Recursos" then return dele end
        return base(nome)
    end
    local function todos(nome)
        return nome == "Recursos" and {dele, meu} or nil
    end
    local arquivo = Dubles.arquivo()
    local sonda = Sonda.nova(arquivo, {classe = "Recursos", funcao = "Porcento"}, achar,
                             Dubles.relogio(0), nil, todos)
    sonda:passo()
    local texto = arquivo.conteudo
    assert(texto:find('{"classe":"Recursos","do_personagem":true,"dono":"Class /Script/Jogo.Heroi","endereco":"0x3100",',
                      1, true), texto)
    assert(texto:find('{"forma":"direta","indice":1,"retorno":1,', 1, true), texto)
    assert(not texto:find("0x3000", 1, true), "a sonda leu o objeto de outro\n" .. texto)
end)

prova("a ponte diz no log quando a descoberta ou a sonda não abrem", function()
    package.loaded["jogos.4347"] = {campos = {}, ganchos = {}}
    package.loaded["config"] = {periodo_ms = 33, reenganchar_a_cada = 60, descoberta = true,
                                procurar_de_novo_ms = 1000, renovar_ms = 5000, todos = false,
                                padroes = {}, descoberta_opcoes = {},
                                sonda = {classe = "Recursos", funcao = "Porcento"}}
    package.loaded["main"] = nil
    local Ponte = require("main")
    local guardada = package.loaded["sonda"]
    package.loaded["sonda"] = nil
    package.preload["sonda"] = function() error("sem o sonda.lua", 0) end
    local abridor = Dubles.abridor()
    local function abrir(caminho, modo)
        if caminho:find("descoberta", 1, true) then
            return nil, caminho .. ": Permission denied"
        end
        return abridor(caminho, modo)
    end
    local ditos = {}
    local ok, erro = pcall(Ponte.montar, {getenv = function(nome)
                                              return ({SteamAppId = "4347", TEMP = "T"})[nome]
                                          end,
                                          relogio = Dubles.relogio(0), abrir = abrir,
                                          achar = function() return Dubles.morto() end,
                                          registrar = function() end, separador = "/",
                                          dizer = function(texto) ditos[#ditos + 1] = texto end})
    package.preload["sonda"], package.loaded["sonda"] = nil, guardada
    assert(ok, tostring(erro))
    igual(ditos[1], "[HefestoPonte] descoberta: T/hefesto-ponte-descoberta-4347.jsonl: Permission denied\n",
          "a descoberta que não abre")
    igual(ditos[2], "[HefestoPonte] sonda: sem o sonda.lua\n", "a sonda que não carrega")
end)

if #falhas > 0 then
    io.stderr:write(table.concat(falhas, "\n"), "\n")
    io.stderr:write(string.format("%d de %d provas falharam\n", #falhas, provas))
    os.exit(1)
end
print(string.format("%d provas passaram", provas))
