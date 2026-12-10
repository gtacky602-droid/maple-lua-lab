if paintRecipe then
 local order,repairs,guide=paintRecipe[1],paintRecipe[2],paintRecipe[3]
 local groups,result={},{}
 for _,c in ipairs(order) do groups[p[3][c]]={} end
 for _,r in ipairs(runs) do local group=groups[r[5]];group[#group+1]=r end
 local i=0
 for _,c in ipairs(order) do
  for _,r in ipairs(groups[p[3][c]]) do
   i=i+1
   local d=guide[i]
   if d==0 then
    result[#result+1]={r[1],r[2],r[3],r[4],r[5]}
   else
    local box=result[#result+1-d]
    local right=math.max(box[1]+box[3],r[1]+r[3])
    local bottom=math.max(box[2]+box[4],r[2]+r[4])
    box[1],box[2]=math.min(box[1],r[1]),math.min(box[2],r[2])
    box[3],box[4]=right-box[1],bottom-box[2]
   end
  end
 end
 assert(i==#guide)
 for _,j in ipairs(repairs) do result[#result+1]=runs[j] end
 runs=result
end
