local Dubles = {}

PropertyTypes = PropertyTypes or {}

local function fname(texto)
    return {ToString = function() return texto end}
end

function Dubles.propriedade(nome, classe, desloc, mascara)
    return {
        GetFName = function() return fname(nome) end,
        GetClass = function() return {GetFName = function() return fname(classe) end} end,
        GetOffset_Internal = function() return desloc end,
        GetFieldMask = function() return mascara or 255 end,
    }
end

function Dubles.classe(nome_completo, propriedades, super)
    local classe = {propriedades = propriedades}
    function classe:IsValid() return true end
    function classe:GetFullName() return nome_completo end
    function classe:ForEachProperty(fazer)
        for _, propriedade in ipairs(self.propriedades) do
            if fazer(propriedade) == true then
                return
            end
        end
    end
    function classe:GetSuperStruct()
        return super or {IsValid = function() return false end}
    end
    return classe
end

function Dubles.objeto(endereco, classe, campos, opcoes)
    local objeto = campos or {}
    opcoes = opcoes or {}
    objeto.IsValid = function() return not opcoes.morto end
    objeto.GetAddress = function() return endereco end
    objeto.GetClass = function() return classe end
    objeto.GetFullName = function() return classe:GetFullName() end
    objeto.IsA = function(_, alvo) return (opcoes.tipos or {})[alvo] == true end
    objeto.GetWorld = function() return opcoes.mundo end
    return objeto
end

function Dubles.morto()
    return {IsValid = function() return false end}
end

function Dubles.arquivo()
    local arquivo = {conteudo = "", posicao = 0, escritas = 0}
    function arquivo:seek(_, pos)
        self.posicao = pos or 0
        return self.posicao
    end
    function arquivo:write(...)
        for _, pedaco in ipairs({...}) do
            local antes = self.conteudo:sub(1, self.posicao)
            local depois = self.conteudo:sub(self.posicao + #pedaco + 1)
            self.conteudo = antes .. pedaco .. depois
            self.posicao = self.posicao + #pedaco
        end
        self.escritas = self.escritas + 1
        return self
    end
    function arquivo:flush() return true end
    function arquivo:close() self.fechado = true end
    return arquivo
end

function Dubles.abridor()
    local abertos = {}
    local function abrir(caminho, modo)
        local arquivo = abertos[caminho]
        if not arquivo then
            arquivo = Dubles.arquivo()
            abertos[caminho] = arquivo
        end
        if modo:sub(1, 1) == "a" then
            arquivo.posicao = #arquivo.conteudo
        elseif modo:sub(1, 1) == "w" then
            arquivo.conteudo, arquivo.posicao = "", 0
        end
        arquivo.modo = modo
        return arquivo
    end
    return abrir, abertos
end

function Dubles.relogio(inicio)
    local relogio = {agora = inicio or 1000}
    setmetatable(relogio, {__call = function(self) return self.agora end})
    return relogio
end

return Dubles
