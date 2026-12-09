import struct
import zlib
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from banners.models import Banner
from empreendimentos.models import Contato, Empreendimento
from trilhas import regras
from trilhas.models import AtividadeTrilha, Execucao, Inscricao, Trilha
from usuarios.models import Usuario


class Command(BaseCommand):
    help = 'Popula o banco de dados com dados de teste/mock (usuários, empreendimentos e trilhas).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--volume', action='store_true',
            help='Acrescenta o volume de referência da F9 (100 empreendimentos, 30 trilhas, '
                 '2.000 execuções), para medir o painel de estatísticas.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Dados de mock nunca vão para produção (RN-MVP-10).')
        self.stdout.write(self.style.NOTICE('Iniciando carga de dados de mock...'))

        # 1. Usuários de teste para cada papel
        usuarios_data = [
            {
                'email': 'admin@sgis.com',
                'nome': 'Administrador Geral',
                'papel': Usuario.Papel.ADMIN,
                'senha': 'admin123',
                'is_staff': True,
                'is_superuser': True,
            },
            {
                'email': 'is@sgis.com',
                'nome': 'Coordenação Incubadora Social',
                'papel': Usuario.Papel.IS,
                'senha': 'is123456',
                'is_staff': False,
                'is_superuser': False,
            },
            {
                'email': 'professor.carlos@sgis.com',
                'nome': 'Prof. Carlos Eduardo',
                'papel': Usuario.Papel.PROFESSOR,
                'senha': 'prof123456',
                'is_staff': False,
                'is_superuser': False,
            },
            {
                'email': 'professora.marina@sgis.com',
                'nome': 'Profa. Marina Silva',
                'papel': Usuario.Papel.PROFESSOR,
                'senha': 'prof123456',
                'is_staff': False,
                'is_superuser': False,
            },
            {
                'email': 'ana.costura@sgis.com',
                'nome': 'Ana Souza (Costura Criativa)',
                'papel': Usuario.Papel.EMPREENDEDOR,
                'senha': 'emp123456',
                'is_staff': False,
                'is_superuser': False,
            },
            {
                'email': 'joao.horta@sgis.com',
                'nome': 'João Pereira (Horta Comunitária)',
                'papel': Usuario.Papel.EMPREENDEDOR,
                'senha': 'emp123456',
                'is_staff': False,
                'is_superuser': False,
            },
            {
                'email': 'rita.padaria@sgis.com',
                'nome': 'Rita Lima (Padaria Pão da Terra)',
                'papel': Usuario.Papel.EMPREENDEDOR,
                'senha': 'emp123456',
                'is_staff': False,
                'is_superuser': False,
            },
        ]

        usuarios = {}
        for item in usuarios_data:
            usuario, created = Usuario.objects.get_or_create(
                email=item['email'],
                defaults={
                    'nome': item['nome'],
                    'papel': item['papel'],
                    'is_staff': item['is_staff'],
                    'is_superuser': item['is_superuser'],
                    'is_active': True,
                },
            )
            # Garante que a senha está devidamente configurada
            usuario.nome = item['nome']
            usuario.papel = item['papel']
            usuario.is_staff = item['is_staff']
            usuario.is_superuser = item['is_superuser']
            usuario.set_password(item['senha'])
            usuario.save()

            status = 'criado' if created else 'atualizado'
            self.stdout.write(f'  [OK] Usuario [{usuario.papel.upper()}] {usuario.email} ({status})')
            usuarios[item['email']] = usuario

        # 2. Empreendimentos de mock
        empreendimentos_data = [
            {
                'nome': 'Atelie Costura Solidaria',
                'tipo': Empreendimento.Tipo.COLETIVO,
                'descricao': '<div>Producao artesanal <strong>sustentavel</strong> e geracao de renda para costureiras locais.</div>',
                'email_contato': 'contato@costurasolidaria.example',
                'telefone_contato': '(55) 3220-0001',
                'representante': usuarios['ana.costura@sgis.com'],
            },
            {
                'nome': 'Horta Urbana Verde Vivo',
                'tipo': Empreendimento.Tipo.ASSOCIACAO,
                'descricao': '<div>Cultivo comunitario de hortalicas organicas com venda direta ao consumidor.</div>',
                'email_contato': 'contato@verdevivo.example',
                'telefone_contato': '(55) 3220-0002',
                'representante': usuarios['joao.horta@sgis.com'],
            },
            {
                'nome': 'Padaria Pao da Terra',
                'tipo': Empreendimento.Tipo.COLETIVO,
                'descricao': '<div>Paes e bolos feitos com farinha de produtores da regiao.</div>',
                'email_contato': 'contato@paodaterra.example',
                'telefone_contato': '(55) 3220-0003',
                'representante': usuarios['rita.padaria@sgis.com'],
            },
        ]

        for emp_info in empreendimentos_data:
            emp, created = Empreendimento.objects.get_or_create(
                nome=emp_info['nome'],
                defaults=emp_info,
            )
            status = 'criado' if created else 'ja existente'
            self.stdout.write(f'  [OK] Empreendimento: {emp.nome} ({status})')

        # 2a. Contatos (F2, EMP-07): dois por empreendimento, um deles responsável.
        contatos_data = {
            'Atelie Costura Solidaria': [
                ('Ana Costa', 'presidente', 'ana@costurasolidaria.example', '(55) 99100-0001', True),
                ('Secretaria', '', 'secretaria@costurasolidaria.example', '(55) 3220-0011', False),
            ],
            'Horta Urbana Verde Vivo': [
                ('Joao Lima', 'coordenador', 'joao@verdevivo.example', '(55) 99100-0002', True),
                ('Marta Rosa', 'tesoureira', 'marta@verdevivo.example', '(55) 99100-0003', False),
            ],
        }
        for nome_emp, contatos in contatos_data.items():
            emp = Empreendimento.objects.get(nome=nome_emp)
            for nome, funcao, email, telefone, responsavel in contatos:
                # Num banco antigo, o contato provisório da migração já é o responsável.
                responsavel = responsavel and not emp.contatos.filter(responsavel=True).exists()
                _, created = Contato.objects.get_or_create(
                    empreendimento=emp, nome=nome,
                    defaults={'funcao': funcao, 'email': email, 'telefone': telefone,
                              'responsavel': responsavel},
                )
                if created:
                    self.stdout.write(f'  [OK] Contato: {nome} ({nome_emp})')

        # 3. Trilhas de mock: as de etapa já existem (migração trilhas/0007);
        #    aqui ganham atividades e são publicadas, junto com uma trilha de professor.
        guia = '<p>Leia o guia: <a href="https://www.sebrae.com.br/">sebrae.com.br</a></p>'
        atividades_por_etapa = {
            Trilha.Etapa.PRE_INCUBACAO: [
                ('Conhecer a Incubadora Social', '', 7),
                ('Descrever o empreendimento', '', 14),
            ],
            Trilha.Etapa.INCUBACAO: [
                ('Organizar entradas e saidas', '', 30),
                ('Guia de fluxo de caixa', guia, None),
            ],
            Trilha.Etapa.DESINCUBACAO: [
                ('Plano de continuidade', '', 30),
            ],
        }
        for etapa, atividades in atividades_por_etapa.items():
            trilha = Trilha.objects.get(etapa=etapa)
            self._preencher_e_publicar(trilha, atividades)
            self.stdout.write(f'  [OK] Trilha de etapa: {trilha.titulo} ({trilha.get_status_display()})')

        trilha_prof, _ = Trilha.objects.get_or_create(
            titulo='Mentoria de Precificacao e Custos',
            defaults={
                'descricao': 'Trilha personalizada focada em definicao de precos, margem e fluxo de caixa.',
                'usuario_criador': usuarios['professor.carlos@sgis.com'],
            },
        )
        self._preencher_e_publicar(trilha_prof, [
            ('Conceitos de custo fixo e variavel', '', 7),
            ('Calcular o preco de um produto', '', 14),
        ])
        self.stdout.write(f'  [OK] Trilha personalizada: {trilha_prof.titulo} ({trilha_prof.get_status_display()})')

        # 4. Painel do professor (F6): um empreendimento em Atenção, um Em dia e um Concluído
        #    na trilha do professor Carlos.
        exemplos_painel = (
            ('Atelie Costura Solidaria', 'atencao'),
            ('Horta Urbana Verde Vivo', 'em_dia'),
            ('Padaria Pao da Terra', 'concluido'),
        )
        for nome_emp, situacao in exemplos_painel:
            emp = Empreendimento.objects.get(nome=nome_emp)
            if Inscricao.objects.filter(empreendimento=emp, trilha=trilha_prof).exists():
                continue
            inscricao = regras.inscrever(emp, trilha_prof, usuarios['is@sgis.com'])
            if situacao == 'atencao':
                inscricao.execucoes.filter(pk=inscricao.execucoes.first().pk).update(
                    prazo=timezone.localdate() - timedelta(days=3),
                )
            elif situacao == 'concluido':
                inscricao.execucoes.update(status=Execucao.Status.CONCLUIDA)
            self.stdout.write(f'  [OK] Inscrição para o painel: {nome_emp} ({situacao})')

        # 5. Banners (F10): um para todos os papéis e um só para empreendedores.
        if options['volume']:
            self._volume(usuarios['professor.carlos@sgis.com'], usuarios['is@sgis.com'])

        exemplos_banner = (
            ('Feira de Economia Solidária', 'Cartaz azul da Feira de Economia Solidária', (0, 0, 143),
             {'para_empreendedores': True, 'para_professores': True, 'para_is': True}, 1),
            ('Edital de apoio a empreendimentos', 'Cartaz roxo do edital de apoio', (64, 0, 255),
             {'para_empreendedores': True}, 2),
        )
        for titulo, alternativo, cor, publico, ordem in exemplos_banner:
            _, created = Banner.objects.get_or_create(
                titulo=titulo,
                defaults={
                    'imagem': _png_liso(1200, 400, cor), 'imagem_tipo': 'image/png',
                    'texto_alternativo': alternativo, 'ordem': ordem,
                    'criado_por': usuarios['is@sgis.com'], **publico,
                },
            )
            if created:
                self.stdout.write(f'  [OK] Banner: {titulo}')

        self.stdout.write(self.style.SUCCESS('\nDados de mock populados com sucesso!'))

    def _volume(self, professor, is_):
        """F9, 3.6 e decisão 7.3: 100 empreendimentos, 30 trilhas com 10 atividades e cada
        empreendimento em 2 trilhas, o que dá 2.000 execuções. Só para medir em desenvolvimento."""
        trilhas = []
        for numero in range(1, 31):
            trilha, _ = Trilha.objects.get_or_create(
                titulo=f'Volume {numero:02d}', defaults={'usuario_criador': professor},
            )
            self._preencher_e_publicar(trilha, [
                (f'Atividade {ordem}', '', 7 * ordem) for ordem in range(1, 11)
            ])
            trilhas.append(trilha)
        status = list(Execucao.Status)
        for numero in range(1, 101):
            conta, _ = Usuario.objects.get_or_create(
                email=f'volume{numero:03d}@sgis.com',
                defaults={'nome': f'Conta Volume {numero:03d}', 'papel': Usuario.Papel.EMPREENDEDOR},
            )
            empreendimento, criado = Empreendimento.objects.get_or_create(
                nome=f'Volume {numero:03d}', defaults={'tipo': 'Serviços', 'representante': conta},
            )
            if not criado:
                continue
            for trilha in (trilhas[numero % 30], trilhas[(numero + 7) % 30]):
                inscricao = regras.inscrever(empreendimento, trilha, is_)
                for indice, execucao in enumerate(inscricao.execucoes.order_by('pk')):
                    Execucao.objects.filter(pk=execucao.pk).update(status=status[(numero + indice) % 4])
        total = Execucao.objects.filter(inscricao__trilha__titulo__startswith='Volume ').count()
        self.stdout.write(f'  [OK] Volume da F9: {total} execuções nas trilhas "Volume"')

    def _preencher_e_publicar(self, trilha, atividades):
        """Cria as atividades que faltam e publica a trilha, se ainda for rascunho."""
        for ordem, (titulo, descricao, dias) in enumerate(atividades, start=1):
            AtividadeTrilha.objects.get_or_create(
                trilha=trilha,
                titulo=titulo,
                defaults={
                    'descricao': descricao,
                    'ordem': ordem,
                    'dias_apos_inscricao': dias,
                },
            )
        if trilha.status == Trilha.Status.RASCUNHO:
            trilha.status = Trilha.Status.PUBLICADA
            trilha.publicada_em = timezone.now()
            trilha.save(update_fields=['status', 'publicada_em'])


def _png_liso(largura, altura, cor):
    """Um PNG de uma cor só, montado em memória, para os banners de exemplo (F10)."""
    def bloco(tipo, dados):
        return struct.pack('>I', len(dados)) + tipo + dados + struct.pack('>I', zlib.crc32(tipo + dados))
    linha = b'\x00' + bytes(cor) * largura
    return (b'\x89PNG\r\n\x1a\n'
            + bloco(b'IHDR', struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0))
            + bloco(b'IDAT', zlib.compress(linha * altura, 9))
            + bloco(b'IEND', b''))
