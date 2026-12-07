:- module(knowledge_base, [evaluate/2, symptom_question/2]).

:- use_module(library(lists)).

% Catálogo de preguntas: el átomo de la izquierda es la clave JSON.
symptom_question(fiebre, "¿Tienes fiebre o sensación de temperatura elevada?").
symptom_question(tos, "¿Tienes tos?").
symptom_question(congestion_nasal, "¿Tienes escurrimiento o congestión nasal?").
symptom_question(estornudos, "¿Has tenido estornudos frecuentes?").
symptom_question(dolor_muscular, "¿Tienes dolor muscular o corporal?").
symptom_question(dolor_cabeza, "¿Tienes dolor de cabeza?").
symptom_question(dolor_garganta, "¿Te duele la garganta?").
symptom_question(dolor_al_tragar, "¿Te duele al tragar?").
symptom_question(inflamacion_garganta, "¿Notas la garganta o las amígdalas inflamadas?").
symptom_question(sed, "¿Tienes mucha sed o la boca muy seca?").
symptom_question(orina_oscura, "¿Tu orina es más oscura o has orinado menos de lo habitual?").
symptom_question(mareo, "¿Tienes mareos o debilidad?").
symptom_question(exposicion_calor, "¿Estuviste expuesto a calor intenso durante un periodo prolongado?").
symptom_question(nauseas, "¿Tienes náuseas?").
symptom_question(confusion, "¿Tienes confusión o dificultad para mantenerte alerta?").
symptom_question(dificultad_respirar, "¿Tienes dificultad para respirar?").
symptom_question(dificultad_tragar_saliva, "¿No puedes tragar saliva o babeas por no poder tragar?").
symptom_question(picazon_ojos, "¿Sientes picazón en los ojos?").
symptom_question(picazon_nariz, "¿Sientes picazón en la nariz?").
symptom_question(lagrimeo, "¿Tienes lagrimeo frecuente?").
symptom_question(vomitos, "¿Has vomitado?").
symptom_question(diarrea, "¿Tienes diarrea?").
symptom_question(dolor_abdominal, "¿Tienes dolor abdominal?").
symptom_question(dolor_cabeza_pulsatil, "¿El dolor de cabeza se siente pulsátil?").
symptom_question(sensibilidad_luz, "¿La luz te molesta más de lo habitual?").

% Reglas demostrativas. Los pesos son coincidencia lógica, no probabilidades clínicas.
disease_rule(posible_gripe, "Posible gripe",
             [fiebre-2, tos-2, dolor_muscular-2, dolor_cabeza-1, dolor_garganta-1],
             "Fiebre, tos y dolores corporales pueden aparecer en un cuadro gripal.").

disease_rule(posible_resfriado, "Posible resfriado común",
             [congestion_nasal-2, estornudos-2, dolor_garganta-1, tos-1],
             "Congestión, estornudos y dolor de garganta pueden aparecer en un resfriado.").

disease_rule(posible_deshidratacion, "Posible deshidratación",
             [sed-2, orina_oscura-2, mareo-1, nauseas-1],
             "Sed, boca seca, mareos y cambios en la orina pueden sugerir deshidratación.").

disease_rule(posible_enfermedad_por_calor, "Posible enfermedad relacionada con el calor",
             [exposicion_calor-2, dolor_cabeza-1, nauseas-1, mareo-2, sed-1],
             "La exposición al calor con mareos, náuseas o dolor de cabeza requiere valorar el estado general.").

disease_rule(posible_faringitis, "Posible faringitis",
             [dolor_garganta-2, dolor_al_tragar-2, fiebre-1, inflamacion_garganta-2],
             "Dolor al tragar, fiebre e inflamación visible pueden aparecer en faringitis; la causa no se determina con estos datos.").

disease_rule(sintomas_de_alergia, "Síntomas compatibles con alergia nasal",
             [estornudos-2, congestion_nasal-2, picazon_ojos-2, picazon_nariz-1, lagrimeo-1],
             "Estornudos, picazón y lagrimeo pueden aparecer con alergias; esta coincidencia no identifica la causa ni confirma una alergia.").

disease_rule(sintomas_digestivos, "Síntomas digestivos",
             [nauseas-1, vomitos-2, diarrea-2, dolor_abdominal-1, fiebre-1],
             "Náuseas, vómitos, diarrea o dolor abdominal pueden tener muchas causas; esta regla solo agrupa síntomas declarados.").

disease_rule(patron_dolor_cabeza, "Patrón de dolor de cabeza",
             [dolor_cabeza_pulsatil-2, sensibilidad_luz-2, nauseas-1, dolor_cabeza-1],
             "El dolor pulsátil y la sensibilidad a la luz pueden aparecer en distintos tipos de cefalea, incluida la migraña; estos datos no permiten diagnosticarla.").

red_flag(dificultad_respirar, "Dificultad para respirar").
red_flag(dificultad_tragar_saliva, "Incapacidad para tragar saliva").
red_flag(confusion, "Confusión o alteración del estado de alerta").

has_symptom(Answers, Symptom) :-
    memberchk(Symptom-true, Answers).

rule_score(Answers, Name, Label, Description, Score, Matched) :-
    disease_rule(Name, Label, Weights, Description),
    findall(W-S, (member(S-W, Weights), has_symptom(Answers, S)), Pairs),
    Pairs \= [],
    findall(W, member(W-_, Pairs), Ws),
    sum_list(Ws, Total),
    findall(W, member(_-W, Weights), AllWs),
    sum_list(AllWs, Max),
    Score is round(100 * Total / Max),
    findall(S, member(_-S, Pairs), Matched).

evaluate(Answers, Result) :-
    findall(Alert, (red_flag(Key, Alert), has_symptom(Answers, Key)), Alerts0),
    ( has_symptom(Answers, exposicion_calor), has_symptom(Answers, confusion)
      -> Alerts = ["Exposición al calor acompañada de confusión" | Alerts0]
      ; Alerts = Alerts0
    ),
    findall(Score-item(Label, Description, Matched),
            rule_score(Answers, _, Label, Description, Score, Matched),
            Raw),
    keysort(Raw, Sorted),
    reverse(Sorted, Descending),
    take_three(Descending, Top),
    maplist(score_json, Top, Matches),
    ( Alerts = [] -> Urgent = false ; Urgent = true ),
    Result = _{urgent:Urgent, alerts:Alerts, matches:Matches}.

score_json(Score-item(Label, Description, Matched),
           _{name:Label, score:Score, description:Description, matched:Matched}).

take_three(List, Three) :-
    length(Prefix, 3),
    append(Prefix, _, List), !,
    Three = Prefix.
take_three(List, List).
