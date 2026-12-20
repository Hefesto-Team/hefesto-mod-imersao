local Caixa = {}
Caixa.__index = Caixa

Caixa.TAMANHO = 1024
Caixa.BATIDA_MS = 250
Caixa.TETO_DE_VALORES = 64

local NOME = "^[a-z][a-z0-9_]*$"

function Caixa.caminho(temp, appid, separador)
    return temp .. (separador or "\\") .. "hefesto-ponte-" .. appid .. ".txt"
end

local function nome_valido(nome)
    return type(nome) == "string" and #nome <= 32 and nome:match(NOME) ~= nil
end

local function numero_valido(valor)
    return type(valor) == "number" and valor == valor and valor ~= math.huge
        and valor ~= -math.huge
end

function Caixa.numero(valor)
    if math.type(valor) == "integer" then
        return tostring(valor)
    end
    return string.format("%.6g", valor)
end

function Caixa.corpo(valores)
    local nomes = {}
    for nome, valor in pairs(valores) do
        if nome_valido(nome) and numero_valido(valor) then
            nomes[#nomes + 1] = nome
        end
    end
    table.sort(nomes)
    local pares = {}
    for i = 1, math.min(#nomes, Caixa.TETO_DE_VALORES) do
        pares[i] = nomes[i] .. "=" .. Caixa.numero(valores[nomes[i]])
    end
    return table.concat(pares, ";")
end

function Caixa.registro(numero, ms, corpo)
    local linha = string.format("HP1|%d|%d|%s|%d\n", numero, ms, corpo, numero)
    if #linha > Caixa.TAMANHO then
        return nil
    end
    return linha .. string.rep(" ", Caixa.TAMANHO - #linha)
end

function Caixa.abrir(caminho, abrir)
    local arquivo = (abrir or io.open)(caminho, "w+b")
    if not arquivo then
        return nil
    end
    return setmetatable({arquivo = arquivo, caminho = caminho, numero = 0, corpo_de_antes = nil,
                         quando = -math.huge}, Caixa)
end

function Caixa:escrever(valores, agora_ms)
    if not self.arquivo then
        return false
    end
    local corpo = Caixa.corpo(valores)
    if corpo == self.corpo_de_antes and agora_ms - self.quando < Caixa.BATIDA_MS then
        return false
    end
    local registro = Caixa.registro(self.numero + 1, math.floor(agora_ms), corpo)
    if not registro then
        return false
    end
    self.numero = self.numero + 1
    self.arquivo:seek("set", 0)
    self.arquivo:write(registro)
    self.arquivo:flush()
    self.corpo_de_antes, self.quando = corpo, agora_ms
    return true
end

function Caixa:fechar()
    if self.arquivo then
        self.arquivo:close()
        self.arquivo = nil
    end
end

return Caixa
