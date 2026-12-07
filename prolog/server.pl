:- use_module(library(http/thread_httpd)).
:- use_module(library(http/http_dispatch)).
:- use_module(library(http/http_json)).
:- use_module(library(http/http_cors)).
:- use_module(knowledge_base).

:- http_handler(root(health), health_handler, []).
:- http_handler(root(evaluate), evaluate_handler, [method(post)]).

server(Port) :-
    http_server(http_dispatch, [port(Port)]).

health_handler(_Request) :-
    reply_json_dict(_{status:ok, engine:"SWI-Prolog"}).

evaluate_handler(Request) :-
    http_read_json_dict(Request, Dict),
    ( get_dict(answers, Dict, Input), is_dict(Input)
    -> dict_pairs(Input, _, Pairs0),
       maplist(valid_answer_pair, Pairs0, Pairs),
       evaluate(Pairs, Result),
       reply_json_dict(Result)
    ; reply_json_dict(_{error:"Se requiere un objeto answers válido"}, [status(400)])
    ).

valid_answer_pair(Key-Value, Atom-Value) :-
    atom_string(Atom, Key),
    memberchk(Value, [true, false]),
    knowledge_base:symptom_question(Atom, _).

:- initialization(main, main).
main :-
    server(5000),
    format(user_error, "Servidor Prolog escuchando en puerto 5000~n", []),
    thread_get_message(_).
