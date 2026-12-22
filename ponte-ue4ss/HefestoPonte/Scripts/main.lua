local pasta = (debug.getinfo(1, "S").source:match("^@?(.*[\\/])") or "")
package.path = pasta .. "?.lua;" .. package.path

local Config = require("config")
local Caixa = require("caixa")
local Leitura = require("leitura")
local Descoberta = require("descoberta")

local Ponte = {}

local function relogio_ms()
    return os.clock() * 1000
end

function Ponte.mapa_do_jogo(appid)
    local ok, mapa = pcall(require, "jogos." .. appid)
    if ok and type(mapa) == "table" then
        return mapa
    end
    return {campos = {}, ganchos = {}, padroes = {}}
end

function Ponte.montar(api)
    local appid = api.getenv("SteamAppId") or api.getenv("SteamGameId") or "0"
    local temp = api.getenv("TEMP") or api.getenv("TMP") or "."
    local separador = api.separador or "\\"
    local mapa = Ponte.mapa_do_jogo(appid)
    local leitura = Leitura.nova(mapa, api.relogio)
    local caixa = Caixa.abrir(Caixa.caminho(temp, appid, separador), api.abrir)
    local achar = Leitura.lembrar(api.achar, api.relogio, Config.procurar_de_novo_ms,
                                  Config.renovar_ms)
    local dizer = api.dizer or print
    local descoberta
    if Config.descoberta then
        local caminho = temp .. separador .. "hefesto-ponte-descoberta-" .. appid .. ".jsonl"
        local arquivo, erro = (api.abrir or io.open)(caminho, "ab")
        if not arquivo then
            dizer("[HefestoPonte] descoberta: " .. tostring(erro or caminho) .. "\n")
        else
            local padroes = {}
            for _, padrao in ipairs(Config.padroes) do padroes[#padroes + 1] = padrao end
            for _, padrao in ipairs(mapa.padroes or {}) do padroes[#padroes + 1] = padrao end
            descoberta = Descoberta.nova(arquivo, padroes, api.relogio, Config.todos,
                                         Config.descoberta_opcoes)
        end
    end
    local sonda
    if Config.sonda then
        local tem, Sonda = pcall(require, "sonda")
        local arquivo, erro
        if tem then
            arquivo, erro = (api.abrir or io.open)(Sonda.caminho(temp, appid, separador), "ab")
        else
            erro = Sonda
        end
        if arquivo then
            sonda = Sonda.nova(arquivo, Config.sonda, api.achar, api.relogio, Config.sonda_opcoes,
                               api.todos)
        else
            dizer("[HefestoPonte] sonda: " .. tostring(erro) .. "\n")
        end
    end
    local erro_dito, erro_da_sonda
    local volta = 0
    return function()
        volta = volta + 1
        if volta % Config.reenganchar_a_cada == 1 then
            leitura:enganchar(api.registrar)
        end
        if mapa.campos and #mapa.campos > 0 then
            leitura:ler((Leitura.personagem(achar)))
        end
        if caixa then
            local valores = leitura:valores()
            valores.ponte_viva = 1
            caixa:escrever(valores, api.relogio())
        end
        if descoberta then
            local ok, segue = pcall(descoberta.passo, descoberta, achar)
            if not ok then
                local texto = tostring(segue)
                if texto ~= erro_dito then
                    erro_dito = texto
                    dizer("[HefestoPonte] descoberta: " .. texto .. "\n")
                end
            elseif segue == false then
                descoberta = nil
            end
        end
        if sonda then
            local ok, segue = pcall(sonda.passo, sonda)
            if not ok then
                local texto = tostring(segue)
                if texto ~= erro_da_sonda then
                    erro_da_sonda = texto
                    dizer("[HefestoPonte] sonda: " .. texto .. "\n")
                end
            elseif segue == false then
                sonda = nil
            end
        end
    end
end

if type(LoopAsync) == "function" and type(ExecuteInGameThread) == "function" then
    local passo = Ponte.montar({
        getenv = os.getenv,
        relogio = relogio_ms,
        abrir = io.open,
        achar = FindFirstOf,
        todos = FindAllOf,
        registrar = RegisterHook,
    })
    LoopAsync(Config.periodo_ms, function()
        ExecuteInGameThread(function()
            local ok, erro = pcall(passo)
            if not ok then
                print("[HefestoPonte] " .. tostring(erro) .. "\n")
            end
        end)
        return false
    end)
    print("[HefestoPonte] ponte de pé\n")
end

return Ponte
