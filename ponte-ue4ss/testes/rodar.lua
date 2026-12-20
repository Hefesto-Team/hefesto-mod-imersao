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
        '{"campo":"ShieldComponent","classe":"Class /Script/Kena.Escudo","desloc":"0x4A8","t":5000,"tipo":"componente"}',
        '"campo":"bShieldUp","comp_desloc":"0x4A8","desloc":"0x1C0","dono":"comp:ShieldComponent","mascara":4',
        '{"campo":"BowCharge","dono":"pawn","t":5000,"tipo":"mudou","valor":0.5}',
        '{"campo":"bShieldUp","dono":"comp:ShieldComponent","t":5000,"tipo":"mudou","valor":1}',
    }
    for _, esperada in ipairs(esperadas) do
        assert(texto:find(esperada, 1, true), "faltou: " .. esperada .. "\n" .. texto)
    end
    assert(not texto:find('"WalkSpeed"', 1, true), "campo sem padrão não entra")
    igual(select(2, texto:gsub('"tipo":"motor"', "")), 4, "o motor sai uma vez por personagem")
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
                                descoberta_a_cada = 30, todos = false, padroes = {}}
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

if #falhas > 0 then
    io.stderr:write(table.concat(falhas, "\n"), "\n")
    io.stderr:write(string.format("%d de %d provas falharam\n", #falhas, provas))
    os.exit(1)
end
print(string.format("%d provas passaram", provas))
