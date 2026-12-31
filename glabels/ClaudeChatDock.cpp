//  ClaudeChatDock.cpp
//
//  Copyright (C) 2026  gLabels Plus contributors
//
//  This file is part of gLabels-qt.
//
//  gLabels-qt is free software: you can redistribute it and/or modify
//  it under the terms of the GNU General Public License as published by
//  the Free Software Foundation, either version 3 of the License, or
//  (at your option) any later version.
//
//  gLabels-qt is distributed in the hope that it will be useful,
//  but WITHOUT ANY WARRANTY; without even the implied warranty of
//  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
//  GNU General Public License for more details.
//
//  You should have received a copy of the GNU General Public License
//  along with gLabels-qt.  If not, see <http://www.gnu.org/licenses/>.
//


#include "ClaudeChatDock.hpp"

#include "AiBridge.hpp"
#include "AiConnectDialog.hpp"
#include "ClaudeActivity.hpp"
#include "ClaudeHost.hpp"
#include "ClaudeStream.hpp"
#include "LabelEditor.hpp"
#include "MainWindow.hpp"
#include "McpServer.hpp"

#include "model/Model.hpp"

#include <QApplication>
#include <QClipboard>
#include <QCoreApplication>
#include <QDateTime>
#include <QDir>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QFile>
#include <QFileDialog>
#include <QFileIconProvider>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QImage>
#include <QImageReader>
#include <QJsonArray>
#include <QJsonDocument>
#include <QKeyEvent>
#include <QLabel>
#include <QLocale>
#include <QMainWindow>
#include <QMenu>
#include <QMimeData>
#include <QPainter>
#include <QPainterPath>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QScrollBar>
#include <QStackedWidget>
#include <QStandardPaths>
#include <QStyle>
#include <QTextBlock>
#include <QTextBrowser>
#include <QTextCursor>
#include <QTextImageFormat>
#include <QTextTable>
#include <QToolButton>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>


namespace
{
        const QString toolPrefix = "mcp__glabels-plus__";


        /// What the user sees while Claude uses a tool
        QString toolDescription( const QString& fullName )
        {
                static const QHash<QString, const char*> names = {
                        { "get_status",        QT_TRANSLATE_NOOP( "ClaudeChatDock", "Looking at your open labels" ) },
                        { "get_format_guide",  QT_TRANSLATE_NOOP( "ClaudeChatDock", "Reading the label format" ) },
                        { "get_label",         QT_TRANSLATE_NOOP( "ClaudeChatDock", "Reading the label" ) },
                        { "set_label_objects", QT_TRANSLATE_NOOP( "ClaudeChatDock", "Updating the label" ) },
                        { "add_objects",       QT_TRANSLATE_NOOP( "ClaudeChatDock", "Adding to the label" ) },
                        { "delete_objects",    QT_TRANSLATE_NOOP( "ClaudeChatDock", "Removing objects" ) },
                        { "render_preview",    QT_TRANSLATE_NOOP( "ClaudeChatDock", "Checking a preview" ) },
                        { "list_templates",    QT_TRANSLATE_NOOP( "ClaudeChatDock", "Searching label templates" ) },
                        { "new_label",         QT_TRANSLATE_NOOP( "ClaudeChatDock", "Creating a new label" ) },
                        { "set_template",      QT_TRANSLATE_NOOP( "ClaudeChatDock", "Changing the label stock" ) },
                        { "list_symbols",      QT_TRANSLATE_NOOP( "ClaudeChatDock", "Searching symbols" ) },
                        { "insert_symbol",     QT_TRANSLATE_NOOP( "ClaudeChatDock", "Inserting a symbol" ) },
                        { "add_image",         QT_TRANSLATE_NOOP( "ClaudeChatDock", "Adding an image" ) },
                        { "save_label",        QT_TRANSLATE_NOOP( "ClaudeChatDock", "Saving the label" ) },
                        { "open_label",        QT_TRANSLATE_NOOP( "ClaudeChatDock", "Opening a label" ) },
                        { "export_pdf",        QT_TRANSLATE_NOOP( "ClaudeChatDock", "Exporting a PDF" ) },
                        { "undo",              QT_TRANSLATE_NOOP( "ClaudeChatDock", "Undoing" ) },
                        { "Read",              QT_TRANSLATE_NOOP( "ClaudeChatDock", "Reading a file" ) },
                        { "Glob",              QT_TRANSLATE_NOOP( "ClaudeChatDock", "Looking for files" ) },
                        { "Grep",              QT_TRANSLATE_NOOP( "ClaudeChatDock", "Searching files" ) },
                };
                QString name = fullName.startsWith( toolPrefix ) ? fullName.mid( toolPrefix.size() ) : fullName;
                auto it = names.find( name );
                if ( it != names.end() )
                {
                        return QCoreApplication::translate( "ClaudeChatDock", it.value() );
                }
                return QCoreApplication::translate( "ClaudeChatDock", "Using %1" ).arg( name );
        }


        QString systemPrompt( int documentId )
        {
                return QString(
                        "You are running inside the gLabels Plus label designer, in its chat panel. The user sees "
                        "the label editor right next to this chat, and every change you make with the glabels-plus "
                        "tools appears there immediately (they can undo it with Ctrl+Z).\n"
                        "The user is chatting from the window with document id %1: work on that document unless "
                        "they ask otherwise. If it has no label yet, help them pick a template and create one.\n"
                        "The panel is narrow: keep replies short and friendly, a sentence or two saying what you "
                        "did or asking one clear question. Don't show XML or code unless asked.\n"
                        "Before saying a design is done, check it with render_preview and fix overlaps, text that "
                        "doesn't fit, and anything outside the label.\n"
                        "Sizes are in millimetres unless the user uses other units. Ask before overwriting files.\n"
                        "The user can attach files and folders to a message; their full paths are listed after "
                        "\"Attached files:\". Use them directly: add_image for pictures and logos, set_merge_data "
                        "for CSV, TSV or JSON data, open_label for .glabels files, and Read for anything else. "
                        "Don't ask the user to type a path for a file they attached.\n"
                        "Attached pictures named pasted-image-* came from the clipboard. If it isn't clear whether one "
                        "is artwork for the label or a screenshot showing you something, Read it to find out." )
                        .arg( documentId );
        }


        /// Where pictures pasted from the clipboard are kept, so Claude can read them.
        /// An open label may still use them, so they are not cleaned up here.
        QString pastedImagesDir()
        {
                return QStandardPaths::writableLocation( QStandardPaths::AppLocalDataLocation ) + "/claude-chat/pasted-images";
        }


        /// A small version of a picture file, or null if it isn't a picture.
        /// size is in device-independent pixels; crop fills it, otherwise the picture fits in it.
        QPixmap thumbnail( const QString& path, const QSize& size, bool crop, qreal dpr )
        {
                QImageReader reader( path );
                reader.setAutoTransform( true );
                QSize full = reader.size();
                if ( !full.isValid() || full.isEmpty() )
                {
                        return QPixmap();
                }
                // The size is before rotation; scaling to a square bound is right either way
                const int bound = qRound( qMax( size.width(), size.height() ) * dpr );
                QSize scaled = full.scaled( bound, bound, crop ? Qt::KeepAspectRatioByExpanding : Qt::KeepAspectRatio );
                if ( crop && qMax( scaled.width(), scaled.height() ) > bound * 8 )
                {
                        scaled = full.scaled( bound * 8, bound * 8, Qt::KeepAspectRatio );      // extremely long pictures
                }
                if ( scaled.width() < full.width() || reader.format().startsWith( "svg" ) )
                {
                        reader.setScaledSize( scaled.expandedTo( QSize( 1, 1 ) ) );
                }
                QImage image = reader.read();
                if ( image.isNull() )
                {
                        return QPixmap();
                }

                const QSize target = size * dpr;
                if ( !crop )
                {
                        if ( image.width() > target.width() || image.height() > target.height() )
                        {
                                image = image.scaled( target, Qt::KeepAspectRatio, Qt::SmoothTransformation );
                        }
                        QPixmap pixmap = QPixmap::fromImage( image );
                        pixmap.setDevicePixelRatio( dpr );
                        return pixmap;
                }

                image = image.scaled( target, Qt::KeepAspectRatioByExpanding, Qt::SmoothTransformation );
                QPixmap pixmap( target );
                pixmap.fill( Qt::transparent );
                QPainter painter( &pixmap );
                painter.setRenderHint( QPainter::Antialiasing );
                QPainterPath clip;
                clip.addRoundedRect( QRectF( QPointF( 0, 0 ), QSizeF( target ) ), 4 * dpr, 4 * dpr );
                painter.setClipPath( clip );
                painter.fillPath( clip, Qt::white );            // dark logos stay visible on a dark theme
                painter.drawImage( ( target.width() - image.width() ) / 2,
                                   ( target.height() - image.height() ) / 2, image );
                painter.end();
                pixmap.setDevicePixelRatio( dpr );
                return pixmap;
        }


        ///
        /// The message box.  Files and pictures that are pasted (with the keyboard or
        /// the context menu) go to the chat as attachments, everything else is text.
        ///
        class ChatInput : public QPlainTextEdit
        {
        public:
                std::function<bool( const QMimeData* )> canAttach;
                std::function<bool( const QMimeData* )> attach;

        protected:
                bool canInsertFromMimeData( const QMimeData* source ) const override
                {
                        return canAttach( source ) || QPlainTextEdit::canInsertFromMimeData( source );
                }

                void insertFromMimeData( const QMimeData* source ) override
                {
                        if ( !canAttach( source ) || !attach( source ) )
                        {
                                QPlainTextEdit::insertFromMimeData( source );
                        }
                }
        };


        ///
        /// A suggestion on the welcome screen: an icon, a title and the message it
        /// sends.  Unlike a plain button the text wraps, so it fits a narrow panel.
        ///
        class SuggestionCard : public QPushButton
        {
        public:
                SuggestionCard( const QIcon& icon, const QString& title, const QString& message )
                {
                        setObjectName( "claudeSuggestion" );
                        setAccessibleName( title );
                        setAccessibleDescription( message );
                        setCursor( Qt::PointingHandCursor );
                        setSizePolicy( QSizePolicy::Preferred, QSizePolicy::Minimum );
                        setStyleSheet( "QPushButton#claudeSuggestion { background: palette(base); "
                                       "border: 1px solid rgba(128, 128, 128, 110); border-radius: 8px; }"
                                       "QPushButton#claudeSuggestion:hover, QPushButton#claudeSuggestion:focus "
                                       "{ border-color: palette(highlight); }"
                                       "QPushButton#claudeSuggestion:pressed { background: palette(alternate-base); }" );

                        auto* iconLabel = new QLabel;
                        iconLabel->setPixmap( icon.pixmap( 24, 24 ) );
                        auto* titleLabel = new QLabel( title );
                        QFont bold = titleLabel->font();
                        bold.setBold( true );
                        titleLabel->setFont( bold );
                        titleLabel->setWordWrap( true );
                        auto* messageLabel = new QLabel( message );
                        messageLabel->setForegroundRole( QPalette::PlaceholderText );
                        messageLabel->setWordWrap( true );

                        auto* text = new QVBoxLayout;
                        text->setSpacing( 1 );
                        text->addWidget( titleLabel );
                        text->addWidget( messageLabel );
                        auto* row = new QHBoxLayout( this );
                        row->setContentsMargins( 10, 8, 10, 8 );
                        row->setSpacing( 10 );
                        row->addWidget( iconLabel );
                        row->addLayout( text, 1 );
                        for ( QLabel* label : { iconLabel, titleLabel, messageLabel } )
                        {
                                label->setAttribute( Qt::WA_TransparentForMouseEvents );
                        }
                }

                QSize sizeHint() const override { return layout()->sizeHint(); }
                QSize minimumSizeHint() const override { return layout()->minimumSize(); }
        };
}


namespace glabels
{

        ClaudeChatDock::ClaudeChatDock( MainWindow* window )
                : QDockWidget( tr("Claude"), window ),
                  mWindow( window )
        {
                setObjectName( "claudeChatDock" );
                setAllowedAreas( Qt::AllDockWidgetAreas );
                setFeatures( QDockWidget::DockWidgetClosable | QDockWidget::DockWidgetMovable |
                             QDockWidget::DockWidgetFloatable );

                //
                // Chat page
                //
                mStatus = new QLabel;
                mStatus->setForegroundRole( QPalette::PlaceholderText );
                mStatus->setToolTip( tr("Chatting with Claude Code on this computer, signed in with your Claude account") );
                mStatus->setMinimumWidth( 1 );          // never widen the panel

                mStopButton = new QToolButton;
                mStopButton->setText( tr("Stop") );
                mStopButton->setToolTip( tr("Stop Claude (Esc)") );
                mStopButton->setAutoRaise( true );
                mStopButton->setVisible( false );
                connect( mStopButton, &QToolButton::clicked, this, &ClaudeChatDock::stop );

                mNewButton = new QToolButton;
                mNewButton->setText( tr("New Chat") );
                mNewButton->setToolTip( tr("Start a new conversation") );
                mNewButton->setAutoRaise( true );
                connect( mNewButton, &QToolButton::clicked, this, &ClaudeChatDock::newChat );

                auto* moreButton = new QToolButton;
                moreButton->setText( QString::fromUtf8( "⋯" ) );          // ⋯
                moreButton->setToolTip( tr("Panel position and settings") );
                moreButton->setAutoRaise( true );
                moreButton->setPopupMode( QToolButton::InstantPopup );
                auto* moreMenu = new QMenu( moreButton );
                moreMenu->addAction( tr("Dock on the &Right"),  this, [this]() { moveTo( Qt::RightDockWidgetArea ); } );
                moreMenu->addAction( tr("Dock on the &Left"),   this, [this]() { moveTo( Qt::LeftDockWidgetArea ); } );
                moreMenu->addAction( tr("Dock at the &Top"),    this, [this]() { moveTo( Qt::TopDockWidgetArea ); } );
                moreMenu->addAction( tr("Dock at the &Bottom"), this, [this]() { moveTo( Qt::BottomDockWidgetArea ); } );
                moreMenu->addAction( tr("&Float in Its Own Window"), this, [this]() { setFloating( true ); } );
                moreMenu->addSeparator();
                moreMenu->addAction( tr("Connect AI &Settings..."), this, [this]() { AiConnectDialog::showDialog( mWindow ); } );
                moreMenu->addAction( tr("&Hide Panel"), this, [this]() { close(); } );
                moreButton->setMenu( moreMenu );

                auto* header = new QHBoxLayout;
                header->setContentsMargins( 8, 4, 4, 4 );
                header->addWidget( mStatus, 1 );
                header->addWidget( mStopButton );
                header->addWidget( mNewButton );
                header->addWidget( moreButton );

                mTranscript = new QTextBrowser;
                mTranscript->setOpenExternalLinks( true );
                mTranscript->setFrameShape( QFrame::NoFrame );
                mTranscript->document()->setDocumentMargin( 10 );

                // Stay at the newest message, also when the panel or the text changes
                // size, until the user scrolls up
                auto* bar = mTranscript->verticalScrollBar();
                connect( bar, &QScrollBar::valueChanged, this, [this, bar]( int value ) {
                        mFollowing = value >= bar->maximum() - 4;
                } );
                connect( bar, &QScrollBar::rangeChanged, this, [this, bar]( int, int maximum ) {
                        if ( mFollowing )
                        {
                                bar->setValue( maximum );
                        }
                } );

                // Welcome screen with suggestions, shown until the first message
                auto* welcome = new QWidget;
                auto* welcomeLayout = new QVBoxLayout( welcome );
                welcomeLayout->setContentsMargins( 14, 12, 14, 12 );
                welcomeLayout->setSpacing( 6 );
                auto* title = new QLabel( tr("What would you like to make?") );
                QFont titleFont = title->font();
                titleFont.setPointSizeF( titleFont.pointSizeF() * 1.35 );
                titleFont.setBold( true );
                title->setFont( titleFont );
                title->setAlignment( Qt::AlignCenter );
                title->setWordWrap( true );
                mWelcomeIntro = new QLabel;
                mWelcomeIntro->setForegroundRole( QPalette::PlaceholderText );
                mWelcomeIntro->setAlignment( Qt::AlignCenter );
                mWelcomeIntro->setWordWrap( true );
                mSuggestionLayout = new QVBoxLayout;
                mSuggestionLayout->setSpacing( 6 );
                welcomeLayout->addStretch( 1 );
                welcomeLayout->addWidget( title );
                welcomeLayout->addWidget( mWelcomeIntro );
                welcomeLayout->addSpacing( 8 );
                welcomeLayout->addLayout( mSuggestionLayout );
                welcomeLayout->addStretch( 1 );

                mWelcome = new QScrollArea;
                mWelcome->setWidget( welcome );
                mWelcome->setWidgetResizable( true );
                mWelcome->setFrameShape( QFrame::NoFrame );
                mWelcome->setHorizontalScrollBarPolicy( Qt::ScrollBarAlwaysOff );
                mWelcome->viewport()->setAutoFillBackground( false );
                welcome->setAutoFillBackground( false );

                auto* input = new ChatInput;
                input->canAttach = []( const QMimeData* data ) { return canAttach( data ); };
                input->attach = [this]( const QMimeData* data ) { return attachFrom( data ); };
                mInput = input;
                mInput->setFrameShape( QFrame::NoFrame );
                mInput->setPlaceholderText( tr("Ask Claude to design or change your label...") );
                mInput->setTabChangesFocus( true );
                mInput->installEventFilter( this );
                mInput->viewport()->installEventFilter( this );          // drag and drop of files
                mTranscript->setAcceptDrops( false );                    // left to the chat page
                mTranscript->viewport()->setAcceptDrops( false );
                int lineHeight = mInput->fontMetrics().lineSpacing();
                mInput->setFixedHeight( lineHeight * 3 + 14 );
                connect( mInput->document(), &QTextDocument::contentsChanged, this, [this, lineHeight]() {
                        int lines = qBound( 3, int( mInput->document()->size().height() ), 8 );
                        mInput->setFixedHeight( lineHeight * lines + 14 );
                        updateSendButton();
                } );

                mSendButton = new QToolButton;
                mSendButton->setText( tr("Send") );
                mSendButton->setToolTip( tr("Send (Enter). Shift+Enter starts a new line.") );
                mSendButton->setEnabled( false );
                connect( mSendButton, &QToolButton::clicked, this, [this]() { send( mInput->toPlainText() ); } );

                mAttachButton = new QToolButton;
                mAttachButton->setIcon( QIcon::fromTheme( "mail-attachment", style()->standardIcon( QStyle::SP_FileIcon ) ) );
                mAttachButton->setText( tr("Attach") );
                mAttachButton->setToolButtonStyle( Qt::ToolButtonTextBesideIcon );
                mAttachButton->setToolTip( tr("Attach files for Claude to use, such as a logo or a data file.\n"
                                              "You can also drop files on the chat, or paste files and pictures.") );
                mAttachButton->setAutoRaise( true );
                connect( mAttachButton, &QToolButton::clicked, this, &ClaudeChatDock::chooseAttachments );

                // Files waiting to be sent, one row each with a remove button
                mAttachmentBar = new QWidget;
                auto* attachmentLayout = new QVBoxLayout( mAttachmentBar );
                attachmentLayout->setContentsMargins( 0, 0, 0, 0 );
                attachmentLayout->setSpacing( 4 );
                mAttachmentScroll = new QScrollArea;
                mAttachmentScroll->setWidget( mAttachmentBar );
                mAttachmentScroll->setWidgetResizable( true );
                mAttachmentScroll->setFrameShape( QFrame::NoFrame );
                mAttachmentScroll->setHorizontalScrollBarPolicy( Qt::ScrollBarAlwaysOff );
                mAttachmentScroll->viewport()->setAutoFillBackground( false );
                mAttachmentBar->setAutoFillBackground( false );
                mAttachmentScroll->setVisible( false );

                auto* buttons = new QHBoxLayout;
                buttons->setContentsMargins( 0, 0, 0, 0 );
                buttons->addWidget( mAttachButton );
                buttons->addStretch( 1 );
                buttons->addWidget( mSendButton );

                // Attachments, message and buttons share one rounded box
                auto* composer = new QFrame;
                composer->setObjectName( "claudeComposer" );
                composer->setStyleSheet( "QFrame#claudeComposer { background: palette(base); "
                                         "border: 1px solid rgba(128, 128, 128, 110); border-radius: 8px; }" );
                auto* composerLayout = new QVBoxLayout( composer );
                composerLayout->setContentsMargins( 6, 6, 6, 6 );
                composerLayout->setSpacing( 4 );
                composerLayout->addWidget( mAttachmentScroll );
                composerLayout->addWidget( mInput );
                composerLayout->addLayout( buttons );

                auto* inputRow = new QHBoxLayout;
                inputRow->setContentsMargins( 8, 4, 8, 8 );
                inputRow->addWidget( composer );

                mChatPage = new QWidget;
                mChatPage->setAcceptDrops( true );
                mChatPage->installEventFilter( this );
                auto* chatLayout = new QVBoxLayout( mChatPage );
                chatLayout->setContentsMargins( 0, 0, 0, 0 );
                chatLayout->setSpacing( 0 );
                chatLayout->addLayout( header );
                chatLayout->addWidget( mTranscript, 1 );
                chatLayout->addWidget( mWelcome, 1 );
                mActivity = new ClaudeActivity( ClaudeActivity::Row );
                chatLayout->addWidget( mActivity );
                chatLayout->addLayout( inputRow );

                mDropHint = new QLabel( tr("Drop to attach"), mChatPage );
                mDropHint->setObjectName( "claudeDropHint" );
                mDropHint->setAlignment( Qt::AlignCenter );
                mDropHint->setAttribute( Qt::WA_TransparentForMouseEvents );      // the drag goes to what is below
                mDropHint->setStyleSheet( "QLabel#claudeDropHint { background: palette(window); color: palette(text); "
                                          "border: 2px dashed palette(highlight); border-radius: 8px; font-weight: bold; }" );
                mDropHint->hide();

                //
                // Claude Code missing
                //
                mMissingText = new QLabel;
                mMissingText->setWordWrap( true );
                mMissingText->setOpenExternalLinks( true );
                mMissingText->setAlignment( Qt::AlignCenter );
                mInstallButton = new QPushButton( tr("Install Claude Code") );
                connect( mInstallButton, &QPushButton::clicked, this, &ClaudeChatDock::installClaudeCode );
                auto* checkAgain = new QPushButton( tr("Check Again") );
                connect( checkAgain, &QPushButton::clicked, this, &ClaudeChatDock::checkInstalled );
                auto* missingPage = new QWidget;
                auto* missingLayout = new QVBoxLayout( missingPage );
                missingLayout->addStretch( 1 );
                missingLayout->addWidget( mMissingText );
                missingLayout->addWidget( mInstallButton, 0, Qt::AlignCenter );
                missingLayout->addWidget( checkAgain, 0, Qt::AlignCenter );
                missingLayout->addStretch( 2 );

                mPages = new QStackedWidget;
                mPages->addWidget( mChatPage );
                mPages->addWidget( missingPage );
                mPages->setMinimumWidth( 260 );
                setWidget( mPages );

                mRenderTimer.setSingleShot( true );
                mRenderTimer.setInterval( 40 );
                connect( &mRenderTimer, &QTimer::timeout, this, &ClaudeChatDock::renderStream );

                mPreviewTimer.setSingleShot( true );
                mPreviewTimer.setInterval( 120 );
                connect( &mPreviewTimer, &QTimer::timeout, this, &ClaudeChatDock::updatePreview );

                setBusy( false );
                updateEmptyState();
        }


        ClaudeChatDock::~ClaudeChatDock()
        {
                if ( mProcess )
                {
                        mProcess->disconnect( this );
                        ClaudeHost::stop( mProcess );
                        mProcess->waitForFinished( 2000 );
                }
                QFile::remove( mPromptFile );
                QFile::remove( mMcpFile );
        }


        void ClaudeChatDock::focusInput()
        {
                mInput->setFocus();
        }


        void ClaudeChatDock::showEvent( QShowEvent* event )
        {
                QDockWidget::showEvent( event );
                checkInstalled();
        }


        bool ClaudeChatDock::eventFilter( QObject* watched, QEvent* event )
        {
                // Files and pictures dropped anywhere on the chat are attached
                if ( watched == mChatPage || watched == mInput->viewport() )
                {
                        switch ( event->type() )
                        {
                        case QEvent::DragEnter:
                        case QEvent::DragMove:
                        {
                                auto* drag = static_cast<QDragMoveEvent*>( event );
                                if ( canAttach( drag->mimeData() ) )
                                {
                                        // Never let the source delete the files, as a move would
                                        drag->setDropAction( Qt::CopyAction );
                                        drag->accept();
                                        showDropHint( true );
                                        return true;
                                }
                                break;
                        }
                        case QEvent::DragLeave:
                                showDropHint( false );
                                break;
                        case QEvent::Drop:
                        {
                                showDropHint( false );
                                auto* drop = static_cast<QDropEvent*>( event );
                                if ( canAttach( drop->mimeData() ) )
                                {
                                        if ( attachFrom( drop->mimeData() ) )
                                        {
                                                drop->setDropAction( Qt::CopyAction );
                                                drop->accept();
                                                mInput->setFocus();
                                        }
                                        else
                                        {
                                                drop->ignore();
                                        }
                                        return true;
                                }
                                break;
                        }
                        default:
                                break;
                        }
                }

                if ( watched == mInput && event->type() == QEvent::KeyPress )
                {
                        auto* key = static_cast<QKeyEvent*>( event );

                        if ( ( key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter )
                             && !( key->modifiers() & Qt::ShiftModifier ) )
                        {
                                send( mInput->toPlainText() );
                                return true;
                        }
                        if ( key->key() == Qt::Key_Escape && mBusy )
                        {
                                stop();
                                return true;
                        }
                }
                return QDockWidget::eventFilter( watched, event );
        }


        void ClaudeChatDock::checkInstalled()
        {
                mClaudePath = AiConnectDialog::findClaudeCode();
                if ( mClaudePath.isEmpty() )
                {
                        mMissingText->setText( tr("<p><b>Claude Code is not installed.</b></p>"
                                                  "<p>This panel talks to the Claude Code program on this computer, "
                                                  "signed in with your own Claude account.</p>"
                                                  "<p>Press Install Claude Code to install it from "
                                                  "<a href=\"https://claude.com/claude-code\">claude.com/claude-code</a>. "
                                                  "Then run <code>claude</code> once in a terminal to sign in.</p>") );
                        mInstallButton->setEnabled( true );
                        mPages->setCurrentIndex( 1 );
                }
                else
                {
                        mPages->setCurrentIndex( 0 );
                }
        }


        void ClaudeChatDock::installClaudeCode()
        {
                mInstallButton->setEnabled( false );
                mMissingText->setText( tr("<p><b>Installing Claude Code...</b></p>"
                                          "<p>This downloads Claude Code and can take a minute.</p>") );
                ClaudeHost::install( this, [this]( bool ok, const QString& output ) {
                        checkInstalled();
                        if ( !ok && mClaudePath.isEmpty() )
                        {
                                mMissingText->setText( tr("<p><b>Claude Code could not be installed.</b></p>"
                                                          "<p>%1</p>"
                                                          "<p>You can install it yourself from "
                                                          "<a href=\"https://claude.com/claude-code\">claude.com/claude-code</a>, "
                                                          "then press Check Again.</p>")
                                                       .arg( output.right( 600 ).toHtmlEscaped() ) );
                                return;
                        }
                        appendNote( tr("Claude Code is installed. If it isn't signed in yet, run claude once in a "
                                       "terminal and sign in with your Claude account."), false );
                } );
        }


        void ClaudeChatDock::moveTo( Qt::DockWidgetArea area )
        {
                setFloating( false );
                mWindow->addDockWidget( area, this );
                show();
        }


        ///////////////////////////////////////////////////////////////////////////
        // Talking to Claude Code
        ///////////////////////////////////////////////////////////////////////////

        void ClaudeChatDock::send( const QString& rawText )
        {
                const QString text = rawText.trimmed();
                if ( ( text.isEmpty() && mAttachments.isEmpty() ) || mBusy )
                {
                        return;
                }
                if ( mClaudePath.isEmpty() )
                {
                        checkInstalled();
                        if ( mClaudePath.isEmpty() )
                        {
                                return;
                        }
                }

                // Chatting here is how the user lets Claude reach the labels
                if ( !AiBridge::isEnabled() )
                {
                        AiBridge::setEnabled( true );
                }

                // Claude may read the attached files and folders; a folder it was not
                // given yet means restarting Claude Code with it (the chat is resumed)
                const QStringList attachments = mAttachments;
                for ( const QString& path : attachments )
                {
                        QFileInfo info( path );
                        QString dir = info.isDir() ? info.absoluteFilePath() : info.absolutePath();
                        if ( !mExtraDirs.contains( dir ) )
                        {
                                mExtraDirs << dir;
                        }
                }
                if ( mProcess && mProcessDirs != mExtraDirs )
                {
                        mProcess->disconnect( this );
                        ClaudeHost::stop( mProcess );
                        mProcess->waitForFinished( 2000 );
                        mProcess->deleteLater();
                        mProcess = nullptr;
                }

                appendUser( text, attachments );
                mInput->clear();
                mAttachments.clear();
                updateAttachmentBar();

                if ( !mProcess && !startProcess() )
                {
                        return;
                }

                QString content = text;
                if ( !attachments.isEmpty() )
                {
                        if ( !content.isEmpty() )
                        {
                                content += "\n\n";
                        }
                        content += "Attached files:";
                        for ( const QString& path : attachments )
                        {
                                content += "\n- " + QDir::toNativeSeparators( path );
                        }
                }

                QJsonObject message{ { "type", "user" },
                                     { "message", QJsonObject{ { "role", "user" }, { "content", content } } } };
                mProcess->write( QJsonDocument( message ).toJson( QJsonDocument::Compact ) + "\n" );
                setBusy( true );
        }


        bool ClaudeChatDock::startProcess()
        {
                // Settings files for this session: our tools, and how to behave in the panel
                QString dir = QStandardPaths::writableLocation( QStandardPaths::AppLocalDataLocation ) + "/claude-chat";
                QDir().mkpath( dir );
                QString stem = QString( "%1/%2-%3" ).arg( dir ).arg( QCoreApplication::applicationPid() )
                                       .arg( AiBridge::documentId( mWindow ) );
                mPromptFile = stem + "-prompt.txt";
                mMcpFile = stem + "-mcp.json";

                QFile prompt( mPromptFile );
                QFile mcp( mMcpFile );
                QJsonObject server{ { "command", ClaudeHost::mcpProgram() },
                                    { "args", QJsonArray::fromStringList( ClaudeHost::mcpArguments() ) } };
                QJsonObject config{ { "mcpServers", QJsonObject{ { "glabels-plus", server } } } };
                if ( !prompt.open( QFile::WriteOnly ) || !mcp.open( QFile::WriteOnly ) )
                {
                        appendNote( tr("Could not write the chat settings in %1.").arg( QDir::toNativeSeparators( dir ) ), true );
                        return false;
                }
                prompt.write( systemPrompt( AiBridge::documentId( mWindow ) ).toUtf8() );
                mcp.write( QJsonDocument( config ).toJson() );
                prompt.close();
                mcp.close();

                QStringList args = {
                        "-p",
                        "--input-format", "stream-json",
                        "--output-format", "stream-json",
                        "--verbose",
                        "--include-partial-messages",
                        "--strict-mcp-config", "--mcp-config", mMcpFile,
                        "--append-system-prompt-file", mPromptFile,
                        // Read-only file access (for logos, data files), plus the label tools
                        "--tools", "Read,Glob,Grep",
                        "--allowedTools", "mcp__glabels-plus,Read,Glob,Grep",
                };
                for ( const QString& dir : mExtraDirs )
                {
                        args << "--add-dir" << dir;
                }
                if ( !mSessionId.isEmpty() )
                {
                        args << "--resume" << mSessionId;
                }

                // Work in the label's folder, so "the logo next to my label" makes sense
                QString cwd = QStandardPaths::writableLocation( QStandardPaths::DocumentsLocation );
                if ( mWindow->model() && !mWindow->model()->fileName().isEmpty() )
                {
                        cwd = mWindow->model()->dirPath();
                }

                QString program;
                ClaudeHost::prepare( mClaudePath, cwd, &program, &args );

                mProcess = new QProcess( this );
                mProcess->setWorkingDirectory( cwd );
                mStdoutBuffer.clear();
                mStderrTail.clear();
                connect( mProcess, &QProcess::readyReadStandardOutput, this, &ClaudeChatDock::onStdout );
                connect( mProcess, &QProcess::readyReadStandardError, this, [this]() {
                        mStderrTail = ( mStderrTail + QString::fromUtf8( mProcess->readAllStandardError() ) ).right( 2000 );
                } );
                connect( mProcess, &QProcess::finished, this, &ClaudeChatDock::onFinished );

                mProcess->start( program, args );
                if ( !mProcess->waitForStarted( 10000 ) )
                {
                        appendNote( tr("Could not start Claude Code (%1): %2").arg( mClaudePath, mProcess->errorString() ), true );
                        mProcess->deleteLater();
                        mProcess = nullptr;
                        return false;
                }
                mProcessDirs = mExtraDirs;
                return true;
        }


        void ClaudeChatDock::stop()
        {
                if ( mProcess && mBusy )
                {
                        // The conversation is kept: the next message resumes it
                        mStopping = true;
                        ClaudeHost::stop( mProcess );
                }
        }


        void ClaudeChatDock::newChat()
        {
                if ( mProcess )
                {
                        mStopping = true;
                        mProcess->disconnect( this );
                        ClaudeHost::stop( mProcess );
                        mProcess->waitForFinished( 2000 );
                        mProcess->deleteLater();
                        mProcess = nullptr;
                }
                mStopping = false;
                mSessionId.clear();
                mExtraDirs.clear();
                mAttachments.clear();
                updateAttachmentBar();
                mTranscript->clear();
                mHasMessages = false;
                endStream();
                setBusy( false );
                updateEmptyState();
                mInput->setFocus();
        }


        void ClaudeChatDock::onStdout()
        {
                mStdoutBuffer += mProcess->readAllStandardOutput();
                int newline;
                while ( ( newline = mStdoutBuffer.indexOf( '\n' ) ) >= 0 )
                {
                        QByteArray line = mStdoutBuffer.left( newline );
                        mStdoutBuffer.remove( 0, newline + 1 );
                        QJsonDocument doc = QJsonDocument::fromJson( line );
                        if ( doc.isObject() )
                        {
                                handleEvent( doc.object() );
                        }
                }
        }


        void ClaudeChatDock::handleEvent( const QJsonObject& event )
        {
                const QString type = event.value( "type" ).toString();

                // Work done by sub-agents is not shown
                if ( !event.value( "parent_tool_use_id" ).isNull() && event.contains( "parent_tool_use_id" ) )
                {
                        return;
                }

                if ( type == "system" && event.value( "subtype" ).toString() == "init" )
                {
                        mSessionId = event.value( "session_id" ).toString();
                        for ( const auto& value : event.value( "mcp_servers" ).toArray() )
                        {
                                QJsonObject server = value.toObject();
                                if ( server.value( "name" ).toString() == "glabels-plus"
                                     && server.value( "status" ).toString() == "failed" )
                                {
                                        appendNote( tr("Claude could not reach the gLabels Plus tools."), true );
                                }
                        }
                }
                else if ( type == "stream_event" )
                {
                        const QJsonObject e = event.value( "event" ).toObject();
                        const QString kind = e.value( "type" ).toString();
                        if ( kind == "content_block_start" )
                        {
                                QJsonObject block = e.value( "content_block" ).toObject();
                                if ( block.value( "type" ).toString() == "tool_use" )
                                {
                                        endStream();
                                        endPreview();
                                        mToolName = block.value( "name" ).toString();
                                        appendTool( mToolName );
                                        setActivity( toolDescription( mToolName ) );
                                }
                        }
                        else if ( kind == "content_block_delta" )
                        {
                                QJsonObject delta = e.value( "delta" ).toObject();
                                if ( delta.value( "type" ).toString() == "text_delta" )
                                {
                                        appendClaudeText( delta.value( "text" ).toString() );
                                        setActivity( tr("Writing a reply") );
                                }
                                else if ( delta.value( "type" ).toString() == "input_json_delta" )
                                {
                                        mToolJson += delta.value( "partial_json" ).toString();
                                        if ( !mPreviewTimer.isActive() )
                                        {
                                                mPreviewTimer.start();
                                        }
                                }
                        }
                        else if ( kind == "content_block_stop" )
                        {
                                renderStream();
                        }
                }
                else if ( type == "user" )
                {
                        endPreview();
                        setActivity( tr("Thinking") );

                        // Tool results: only failures are worth a line
                        for ( const auto& value : event.value( "message" ).toObject().value( "content" ).toArray() )
                        {
                                QJsonObject block = value.toObject();
                                if ( block.value( "type" ).toString() == "tool_result" && block.value( "is_error" ).toBool() )
                                {
                                        appendNote( tr("That step didn't work; Claude will try another way."), false );
                                }
                        }
                }
                else if ( type == "result" )
                {
                        endStream();
                        if ( event.value( "is_error" ).toBool() || event.value( "subtype" ).toString() != "success" )
                        {
                                QString text = event.value( "result" ).toString();
                                if ( text.contains( "login", Qt::CaseInsensitive ) || text.contains( "API key", Qt::CaseInsensitive ) )
                                {
                                        text = tr("Claude Code is not signed in. Open a terminal, run claude once and sign in, "
                                                  "then send your message again.");
                                }
                                else if ( text.isEmpty() )
                                {
                                        text = tr("Claude stopped before finishing (%1).").arg( event.value( "subtype" ).toString() );
                                }
                                appendNote( text, true );
                        }
                        setBusy( false );
                }
        }


        void ClaudeChatDock::onFinished( int exitCode, QProcess::ExitStatus status )
        {
                endStream();
                if ( mStopping )
                {
                        appendNote( tr("Stopped."), false );
                }
                else if ( mBusy || status != QProcess::NormalExit || exitCode != 0 )
                {
                        QString detail = mStderrTail.trimmed().split( '\n' ).last();
                        appendNote( detail.isEmpty() ? tr("Claude Code stopped unexpectedly.")
                                                     : tr("Claude Code stopped: %1").arg( detail ), true );
                }
                mStopping = false;
                mProcess->deleteLater();
                mProcess = nullptr;          // the next message starts it again, resuming the chat
                setBusy( false );
        }


        void ClaudeChatDock::setBusy( bool busy )
        {
                mBusy = busy;
                mStopButton->setVisible( busy );
                updateSendButton();
                if ( busy )
                {
                        mStatus->setText( tr("Claude is working") );
                        mActivity->start( QString() );
                        setActivity( tr("Thinking") );
                }
                else
                {
                        mStatus->setText( tr("Ready") );
                        mActivity->stop();
                        endPreview();
                        mWindow->labelEditor()->setAssistantStatus( QString() );
                }
        }


        void ClaudeChatDock::setActivity( const QString& text )
        {
                if ( mBusy )
                {
                        mActivity->setText( text );
                        mWindow->labelEditor()->setAssistantStatus( tr("Claude: %1").arg( text ) );
                }
        }


        ///
        /// Show the objects Claude has written so far in the label editor.  The label
        /// changes only when the finished edit arrives through AiBridge.
        ///
        void ClaudeChatDock::updatePreview()
        {
                const bool replaces = mToolName == toolPrefix + "set_label_objects";
                if ( !mBusy || !mWindow->model() || ( !replaces && mToolName != toolPrefix + "add_objects" ) )
                {
                        return;
                }
                const QJsonObject args = ClaudeStream::partialArguments( mToolJson );
                if ( args.contains( "document" ) && args.value( "document" ).toInt() != AiBridge::documentId( mWindow ) )
                {
                        return;
                }
                int count = 0;
                const QString xml = ClaudeStream::finishedObjects( args.value( "objects_xml" ).toString(), &count );
                if ( count <= mPreviewCount )
                {
                        return;
                }
                const QList<model::ModelObject*> objects = AiBridge::previewObjects( xml, mWindow->model() );
                if ( objects.isEmpty() )
                {
                        return;
                }
                if ( mPreviewCount == 0 )
                {
                        mWindow->showEditorPage();
                }
                mPreviewCount = count;
                mWindow->labelEditor()->setAssistantPreview( objects, replaces );
                setActivity( tr("Drawing object %1").arg( count ) );
        }


        void ClaudeChatDock::endPreview()
        {
                mPreviewTimer.stop();
                mToolName.clear();
                mToolJson.clear();
                mPreviewCount = 0;
                mWindow->labelEditor()->clearAssistantPreview();
        }


        void ClaudeChatDock::updateSendButton()
        {
                mSendButton->setEnabled( !mBusy && ( !mInput->toPlainText().trimmed().isEmpty() || !mAttachments.isEmpty() ) );
        }


        ///////////////////////////////////////////////////////////////////////////
        // Attachments
        ///////////////////////////////////////////////////////////////////////////

        void ClaudeChatDock::chooseAttachments()
        {
                QString dir = QStandardPaths::writableLocation( QStandardPaths::DocumentsLocation );
                if ( !mAttachments.isEmpty() )
                {
                        dir = QFileInfo( mAttachments.last() ).absolutePath();
                }
                else if ( mWindow->model() && !mWindow->model()->fileName().isEmpty() )
                {
                        dir = mWindow->model()->dirPath();
                }

                QStringList files = QFileDialog::getOpenFileNames(
                        this, tr("Attach Files for Claude"), dir,
                        tr("All files (*);;"
                           "Images (*.png *.jpg *.jpeg *.gif *.bmp *.svg *.webp);;"
                           "Data files (*.csv *.tsv *.txt *.json);;"
                           "gLabels files (*.glabels)") );

                QList<QUrl> urls;
                for ( const QString& file : files )
                {
                        urls << QUrl::fromLocalFile( file );
                }
                addAttachments( urls );
                mInput->setFocus();
        }


        bool ClaudeChatDock::addAttachments( const QList<QUrl>& urls )
        {
                bool added = false;
                for ( const QUrl& url : urls )
                {
                        if ( !url.isLocalFile() )
                        {
                                continue;
                        }
                        QFileInfo info( url.toLocalFile() );
                        if ( !info.exists() )
                        {
                                continue;
                        }
                        QString path = info.absoluteFilePath();
                        if ( !mAttachments.contains( path ) )
                        {
                                mAttachments << path;
                        }
                        added = true;
                }
                if ( added )
                {
                        updateAttachmentBar();
                }
                return added;
        }


        bool ClaudeChatDock::canAttach( const QMimeData* data )
        {
                if ( !data )
                {
                        return false;
                }
                const QList<QUrl> urls = data->urls();
                for ( const QUrl& url : urls )
                {
                        if ( url.isLocalFile() )
                        {
                                return true;
                        }
                }
                // Office programs offer copied text as a picture too: that is text.  A
                // picture from a web browser can come with its address.
                return data->hasImage() && ( !urls.isEmpty() || data->text().trimmed().isEmpty() );
        }


        bool ClaudeChatDock::attachFrom( const QMimeData* data )
        {
                if ( addAttachments( data->urls() ) )
                {
                        return true;
                }
                return data->hasImage() && addPastedImage( qvariant_cast<QImage>( data->imageData() ) );
        }


        bool ClaudeChatDock::addPastedImage( const QImage& image )
        {
                if ( image.isNull() )
                {
                        return false;
                }
                const QString dir = pastedImagesDir();
                QDir().mkpath( dir );
                const QString stem = dir + "/pasted-image-" + QDateTime::currentDateTime().toString( "yyyyMMdd-HHmmss-zzz" );
                QString path = stem + ".png";
                for ( int i = 2; QFileInfo::exists( path ); i++ )
                {
                        path = QString( "%1-%2.png" ).arg( stem ).arg( i );
                }
                if ( !image.save( path, "PNG" ) )
                {
                        QFile::remove( path );
                        appendNote( tr("Could not save the pasted picture in %1.").arg( QDir::toNativeSeparators( dir ) ), true );
                        return false;
                }
                return addAttachments( { QUrl::fromLocalFile( path ) } );
        }


        void ClaudeChatDock::showDropHint( bool show )
        {
                if ( show )
                {
                        mDropHint->setGeometry( mChatPage->rect().adjusted( 6, 6, -6, -6 ) );
                        mDropHint->raise();
                }
                mDropHint->setVisible( show );
        }


        void ClaudeChatDock::removeAttachment( const QString& path )
        {
                mAttachments.removeAll( path );
                updateAttachmentBar();
        }


        void ClaudeChatDock::updateAttachmentBar()
        {
                auto* layout = mAttachmentBar->layout();
                while ( QLayoutItem* item = layout->takeAt( 0 ) )
                {
                        if ( item->widget() )
                        {
                                item->widget()->deleteLater();
                        }
                        delete item;
                }

                QFileIconProvider icons;
                for ( const QString& path : mAttachments )
                {
                        QFileInfo info( path );

                        auto* row = new QFrame;
                        row->setObjectName( "claudeAttachment" );
                        row->setStyleSheet( "QFrame#claudeAttachment { background: palette(alternate-base); "
                                            "border: 1px solid rgba(128, 128, 128, 80); border-radius: 6px; }" );
                        row->setToolTip( QDir::toNativeSeparators( path ) );
                        auto* rowLayout = new QHBoxLayout( row );
                        rowLayout->setContentsMargins( 4, 4, 4, 4 );
                        rowLayout->setSpacing( 6 );

                        // Pictures show what they are, other files their icon
                        auto* icon = new QLabel;
                        icon->setFixedSize( 36, 36 );
                        icon->setAlignment( Qt::AlignCenter );
                        QPixmap picture = info.isFile() ? thumbnail( path, QSize( 36, 36 ), true, devicePixelRatioF() ) : QPixmap();
                        icon->setPixmap( picture.isNull() ? icons.icon( info ).pixmap( 24, 24 ) : picture );

                        const bool pasted = info.absolutePath() == QFileInfo( pastedImagesDir() ).absoluteFilePath();
                        const QString title = pasted ? tr("Pasted picture") : info.fileName().isEmpty() ? path : info.fileName();
                        const QString detail = info.isDir() ? tr("Folder") : QLocale().formattedDataSize( info.size(), 1 );
                        auto* name = new QLabel( QString( "%1<br><small>%2</small>" ).arg( title.toHtmlEscaped(), detail.toHtmlEscaped() ) );
                        name->setTextFormat( Qt::RichText );
                        name->setMinimumWidth( 1 );          // never widen the panel

                        auto* remove = new QToolButton;
                        remove->setText( QString::fromUtf8( "\u00d7" ) );          // ×
                        remove->setToolTip( tr("Remove this attachment") );
                        remove->setAccessibleName( tr("Remove %1").arg( title ) );
                        remove->setAutoRaise( true );
                        connect( remove, &QToolButton::clicked, this, [this, path]() { removeAttachment( path ); } );

                        rowLayout->addWidget( icon );
                        rowLayout->addWidget( name, 1 );
                        rowLayout->addWidget( remove );
                        layout->addWidget( row );
                }

                // Up to three rows, then it scrolls to the newest
                const int count = int( mAttachments.size() );
                if ( count > 0 )
                {
                        const int rowHeight = layout->itemAt( 0 )->widget()->sizeHint().height();
                        const int rows = qMin( count, 3 );
                        mAttachmentScroll->setFixedHeight( rows * rowHeight + ( rows - 1 ) * layout->spacing() );
                }
                mAttachmentScroll->setVisible( count > 0 );
                QTimer::singleShot( 0, this, [this]() {
                        mAttachmentScroll->verticalScrollBar()->setValue( mAttachmentScroll->verticalScrollBar()->maximum() );
                } );
                updateSendButton();
        }


        ///////////////////////////////////////////////////////////////////////////
        // Transcript
        ///////////////////////////////////////////////////////////////////////////

        bool ClaudeChatDock::isFollowing() const
        {
                return mFollowing;
        }


        void ClaudeChatDock::scrollToEndIfFollowing( bool following )
        {
                mFollowing = following;
                if ( following )
                {
                        mTranscript->verticalScrollBar()->setValue( mTranscript->verticalScrollBar()->maximum() );
                }
        }


        void ClaudeChatDock::updateEmptyState()
        {
                mTranscript->setVisible( mHasMessages );
                mWelcome->setVisible( !mHasMessages );
                if ( !mHasMessages )
                {
                        updateSuggestions();
                }
        }


        void ClaudeChatDock::labelChanged()
        {
                updateEmptyState();
        }


        void ClaudeChatDock::updateSuggestions()
        {
                while ( QLayoutItem* item = mSuggestionLayout->takeAt( 0 ) )
                {
                        if ( item->widget() )
                        {
                                item->widget()->hide();
                                item->widget()->deleteLater();
                        }
                        delete item;
                }

                struct Suggestion
                {
                        const char* icon;
                        QString     title;
                        QString     message;          // shown under the title and sent as is
                };
                QList<Suggestion> suggestions;
                if ( mWindow->model() )
                {
                        mWelcomeIntro->setText( tr("Claude can change the label you have open. Undo anything with Ctrl+Z.") );
                        suggestions = {
                                { "glabels-object-properties", tr("Check this label"),  tr("Check this label for text that doesn't fit") },
                                { "glabels-text",              tr("Improve the layout"), tr("Tidy up the layout and alignment of this label") },
                                { "glabels-barcode",           tr("Add a QR code"),     tr("Add a QR code that links to my website") },
                                { "glabels-merge",             tr("Fill in from a list"), tr("Help me print this label for every row of a spreadsheet") },
                        };
                }
                else
                {
                        mWelcomeIntro->setText( tr("Describe a label and Claude builds it in the editor.") );
                        suggestions = {
                                { "glabels-barcode",  tr("Shipping label"),  tr("Design a 100 × 150 mm shipping label with a barcode") },
                                { "glabels-text",     tr("Price tag"),       tr("Make a price tag for 40 × 30 mm thermal labels") },
                                { "glabels-file-new", tr("Address labels"),  tr("Make a sheet of address labels") },
                                { "glabels-merge",    tr("Labels from a list"), tr("Help me make labels from a spreadsheet") },
                        };
                }
                for ( const Suggestion& suggestion : suggestions )
                {
                        auto* card = new SuggestionCard( QIcon::fromTheme( suggestion.icon ), suggestion.title, suggestion.message );
                        const QString message = suggestion.message;
                        connect( card, &QPushButton::clicked, this, [this, message]() { send( message ); } );
                        mSuggestionLayout->addWidget( card );
                }
        }


        void ClaudeChatDock::appendUser( const QString& text, const QStringList& attachments )
        {
                endStream();
                mTurnHeaderShown = false;
                mHasMessages = true;
                updateEmptyState();

                QTextCursor cursor( mTranscript->document() );
                cursor.movePosition( QTextCursor::End );
                if ( !mTranscript->document()->isEmpty() )
                {
                        cursor.insertBlock( QTextBlockFormat() );
                }

                QColor bubble = palette().color( QPalette::Highlight );
                bubble.setAlpha( 40 );
                QTextTableFormat format;
                format.setAlignment( Qt::AlignRight );
                format.setBorder( 0 );
                format.setCellPadding( 8 );
                format.setTopMargin( 6 );
                format.setBottomMargin( 2 );
                format.setBackground( bubble );
                QTextTable* table = cursor.insertTable( 1, 1, format );
                QTextCursor cell = table->cellAt( 0, 0 ).firstCursorPosition();
                cell.insertText( text, QTextCharFormat() );

                if ( !attachments.isEmpty() )
                {
                        QTextCharFormat fileFormat;
                        fileFormat.setForeground( palette().color( QPalette::PlaceholderText ) );
                        fileFormat.setFontPointSize( QApplication::font().pointSizeF() * 0.92 );
                        bool first = text.isEmpty();
                        for ( const QString& path : attachments )
                        {
                                if ( !first )
                                {
                                        cell.insertBlock( QTextBlockFormat(), fileFormat );
                                }
                                first = false;

                                // Pictures are shown in the message
                                const QPixmap picture = QFileInfo( path ).isFile()
                                        ? thumbnail( path, QSize( 120, 90 ), false, devicePixelRatioF() ) : QPixmap();
                                if ( !picture.isNull() )
                                {
                                        const QUrl resource( "attachment:" + QString::number( picture.cacheKey() ) );
                                        mTranscript->document()->addResource( QTextDocument::ImageResource, resource, picture );
                                        QTextImageFormat imageFormat;
                                        imageFormat.setName( resource.toString() );
                                        imageFormat.setWidth( picture.deviceIndependentSize().width() );
                                        imageFormat.setHeight( picture.deviceIndependentSize().height() );
                                        imageFormat.setToolTip( QDir::toNativeSeparators( path ) );
                                        cell.insertImage( imageFormat );
                                        continue;
                                }

                                fileFormat.setToolTip( QDir::toNativeSeparators( path ) );
                                QString name = QFileInfo( path ).fileName();
                                cell.insertText( tr("Attached: %1").arg( name.isEmpty() ? path : name ), fileFormat );
                        }
                }

                scrollToEndIfFollowing( true );
        }


        void ClaudeChatDock::appendClaudeText( const QString& delta )
        {
                if ( mStreamStart < 0 )
                {
                        bool following = isFollowing();
                        QTextCursor cursor( mTranscript->document() );
                        cursor.movePosition( QTextCursor::End );
                        cursor.insertBlock( QTextBlockFormat(), QTextCharFormat() );
                        if ( !mTurnHeaderShown )
                        {
                                QTextCharFormat name;
                                name.setFontWeight( QFont::Bold );
                                name.setForeground( QColor( 0xd9, 0x77, 0x57 ) );      // Claude orange
                                cursor.insertText( tr("Claude"), name );
                                cursor.insertBlock( QTextBlockFormat(), QTextCharFormat() );
                                mTurnHeaderShown = true;
                        }
                        mStreamStart = cursor.position();
                        mStreamText.clear();
                        scrollToEndIfFollowing( following );
                }
                mStreamText += delta;
                if ( !mRenderTimer.isActive() )
                {
                        mRenderTimer.start();
                }
        }


        void ClaudeChatDock::renderStream()
        {
                if ( mStreamStart < 0 )
                {
                        return;
                }
                mRenderTimer.stop();
                bool following = isFollowing();

                QTextCursor cursor( mTranscript->document() );
                cursor.setPosition( mStreamStart );
                cursor.movePosition( QTextCursor::End, QTextCursor::KeepAnchor );
                cursor.removeSelectedText();
                cursor.insertMarkdown( mStreamText.trimmed(), QTextDocument::MarkdownDialectGitHub );

                scrollToEndIfFollowing( following );
        }


        void ClaudeChatDock::endStream()
        {
                renderStream();
                mStreamStart = -1;
                mStreamText.clear();
        }


        void ClaudeChatDock::appendTool( const QString& toolName )
        {
                bool following = isFollowing();
                QTextCursor cursor( mTranscript->document() );
                cursor.movePosition( QTextCursor::End );
                cursor.insertBlock( QTextBlockFormat(), QTextCharFormat() );

                QTextCharFormat format;
                format.setForeground( palette().color( QPalette::PlaceholderText ) );
                format.setFontPointSize( QApplication::font().pointSizeF() * 0.92 );
                cursor.insertText( QString::fromUtf8( "◦ " ) + toolDescription( toolName ), format );
                scrollToEndIfFollowing( following );
        }


        void ClaudeChatDock::appendNote( const QString& text, bool error )
        {
                bool following = isFollowing();
                QTextCursor cursor( mTranscript->document() );
                cursor.movePosition( QTextCursor::End );
                cursor.insertBlock( QTextBlockFormat(), QTextCharFormat() );

                QTextCharFormat format;
                format.setForeground( error ? QColor( 0xc0, 0x39, 0x2b ) : palette().color( QPalette::PlaceholderText ) );
                cursor.insertText( text, format );
                mHasMessages = true;
                updateEmptyState();
                scrollToEndIfFollowing( following );
        }

}
