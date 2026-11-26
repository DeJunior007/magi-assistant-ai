# Roteiro da modelagem 3D da Condessa pet (execução autônoma)

> **Suspenso em 2026-11-05:** o Pedro abandonou o 3D. Ver "Mudança de rumo" em `APROVACAO-2026-10-29.md`.

O objetivo é o Claude executar a modelagem do começo ao fim, perguntando ao Pedro só nos marcos.
As decisões abaixo já estão tomadas e não precisam de pergunta. Decisões de origem:
`APROVACAO-2026-10-29.md`, com o estilo das Guerreiras do K-Pop e o rosto 2D.

## Estado em 2026-10-30
- **Arquivo de trabalho:** `~/.local/share/magi/condessa-pet/blender/condessa_base.blend`, aberto no
  Blender 5.2.3 com o MCP do Blender ligado. As cópias são `condessa_base_v6.blend` (base antiga) e
  `condessa_base_apose.blend` (corpo Tripo em A-pose).
- **Corpo:** `corpo.tripo`, gerado no Tripo. Tem 29 mil vértices, sem duplicados e com buracos
  fechados, está em T-pose e ligado ao `esqueleto.jogo`: 65 ossos de deformação no padrão
  Rigodotify/Unreal, os mesmos nomes da Quaternius. Os pesos vêm do bone heat, com suavização leve
  e no máximo 4 ossos por vértice.
- **Rig de controle:** `Armature` (Rigify, gerado do `metarig.condessa`). Fica oculto e só serve
  para animar à mão.
- **Animações:** as da Universal Animation Library (CC0), em
  `~/Documentos/condessa-pet/animacoes/`, transferidas por `tools/condessa_pet/blender/retarget_ual.py`.
  Já entraram Idle, Idle_Talking, Dance, Walk, Sitting_Idle e Spell_Simple_Idle.
- **Peças do Tripo, importadas e ainda não vestidas:** `tripo_roupa_padrao`, `tripo_cabelo_solto`,
  `tripo_cabelo_chiquinhas` e `tripo_kigurumi`.

## Etapas, cada uma com o critério que o Claude confere sozinho (look + medição)
1. **Preparar a peça:** reduzir para 25–40 mil vértices, juntar duplicados, fechar buracos
   pequenos (o kigurumi tem um buraco atrás do capuz e os cabelos têm a "máscara" do rosto, que
   é removida), aplicar as transformações.
   *Pronto quando:* não há bordas abertas visíveis nas vistas frente, costas e 3/4.
2. **Encaixar no corpo:**
   - Roupas e kigurumi: o esqueleto é posado em A-pose para casar com a peça, e a peça é
     alinhada por altura (sola no chão, gola no pescoço) e ajustada por região (pernas/botas em
     cada perna, mangas em cada braço, tronco) com deformação suave tipo lattice.
   - Cabelos: alinhados à cabeça, pelo topo do crânio e pela linha da franja.
   *Pronto quando:* a pele não atravessa a peça na pose A nem na pose T (com no máximo 2 mm de
   folga) e a peça não flutua mais de 1 cm do corpo.
3. **Levar a peça para a T-pose:** por um esqueleto temporário com repouso em A, posado de volta
   para o repouso T do `esqueleto.jogo`, aplicando a deformação.
4. **Pesos:** transferidos do corpo (Data Transfer pelo vértice mais próximo), com suavização leve.
   Os cabelos têm 100% no `Head`. A física fica para a etapa 7.
   *Pronto quando:* em Idle, Dance, Walk e Sitting a roupa acompanha o corpo sem rasgar e sem a
   pele aparecer por dentro em mais do que detalhes pequenos. Os frames-chave são conferidos.
5. **Visual toon:** cada peça vira cor chapada da paleta. A textura do Tripo é quantizada para as
   cores da paleta, com sombreado de anime (cel shading) em 2 tons e contorno (Solidify invertido).
6. **Rosto 2D:** o rosto do Tripo recebe a cor da pele, e por cima entram planos-decalque com as
   camadas de `concepts/condessa-pet/10..17`: íris, brilhos, cílios, olho fechado, ^ e piscadinha.
   Entram também a sobrancelha (tirada da ficha 01) e as bocas da `08`. Expressão é troca de
   camada.
7. **Física:** spring bones (VRM) na capa, na saia, nas maria-chiquinhas, no cabelo solto e no
   rabo do kigurumi.
8. **Exportar o VRM 1.0** com o add-on VRM (o mapeamento humanoide segue os nomes do Rigodotify)
   e as expressões como binds de textura.

## Quando perguntar ao Pedro
Só nos marcos, mostrando a folha renderizada: **(a)** roupa padrão vestida e dançando, **(b)** os
dois cabelos, **(c)** o kigurumi, **(d)** rosto 2D com as expressões, **(e)** VRM final. Entre os
marcos o Claude decide sozinho, inclusive refazer uma etapa que não passou no critério.
Gerar peça nova no Tripo (gasta crédito) só em caso de refação, no máximo uma vez por peça.
